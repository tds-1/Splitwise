"""
Enhanced API views for full-featured Splitwise wrapper
Provides comprehensive endpoints for expenses, groups, friends, and analytics
"""

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional

from django.db.models import Q, Sum, Avg
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination

from .decorators import is_authenticated
from .models import SplitwiseUser, SplitwiseGroup, SplitwiseExpense, BalanceSnapshot, SplitwiseTransaction
from .utils import SplitwiseUtils, SplitwiseAPIError, SplitwiseRateLimitError
from .serializers import (
    ExpenseSerializer,
    FriendSerializer, 
    GroupSerializer,
    UserSerializer,
    SplitwiseTransactionSerializer
)

logger = logging.getLogger(__name__)


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class BaseAPIView(APIView):
    """Base view with common error handling"""
    
    def _parse_date_safely(self, date_str):
        """Safely parse date strings from Splitwise API"""
        if not date_str:
            return None
        try:
            # Convert ISO format to YYYY-MM-DD
            if isinstance(date_str, str) and 'T' in date_str:
                return date_str.split('T')[0]
            return date_str
        except Exception as e:
            logger.warning(f"Error parsing date {date_str}: {e}")
            return None
    
    def handle_splitwise_error(self, e: Exception):
        """Handle Splitwise API errors consistently"""
        if isinstance(e, SplitwiseRateLimitError):
            return Response(
                {"error": "Rate limit exceeded. Please try again later."},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        elif isinstance(e, SplitwiseAPIError):
            return Response(
                {"error": str(e), "status_code": getattr(e, 'status_code', None)},
                status=status.HTTP_400_BAD_REQUEST
            )
        else:
            logger.error(f"Unexpected error: {str(e)}")
            return Response(
                {"error": "An unexpected error occurred"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


# =============================================================================
# User Management Views
# =============================================================================

class UserInfoV2View(BaseAPIView):
    """Enhanced user information endpoint"""
    
    @is_authenticated()
    def get(self, request):
        try:
            utils = SplitwiseUtils(request.access_token)
            user_info = utils.get_current_user()
            
            if user_info:
                # Update or create user record
                user_obj, created = SplitwiseUser.objects.update_or_create(
                    splitwise_user_id=str(user_info.getId()),
                    defaults={
                        'email': user_info.getEmail(),
                        'first_name': user_info.getFirstName(),
                        'last_name': user_info.getLastName() or '',
                        'picture': user_info.getPicture() or '',
                        'access_token': request.access_token,
                        'is_active': True,
                    }
                )
                
                serializer = UserSerializer(user_info)
                return Response({
                    "result": serializer.data,
                    "cached": not created
                }, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Failed to fetch user info"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)


class UserBalancesView(BaseAPIView):
    """Get user's overall balances across all friends and groups"""
    
    @is_authenticated()
    def get(self, request):
        try:
            utils = SplitwiseUtils(request.access_token)
            current_user = utils.get_current_user()
            
            if not current_user:
                return Response(
                    {"error": "Failed to fetch user info"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Get friends with balances
            friends = utils.get_friends()
            balances = {
                'total_owed_to_you': 0,
                'total_you_owe': 0,
                'by_friend': [],
                'by_currency': {}
            }
            
            for friend in friends:
                try:
                    friend_balances = friend.getBalances() if hasattr(friend, 'getBalances') else []
                    if friend_balances:
                        for balance in friend_balances:
                            try:
                                amount = float(balance.getAmount() if hasattr(balance, 'getAmount') else 0)
                                currency = balance.getCurrencyCode() if hasattr(balance, 'getCurrencyCode') else 'INR'
                                
                                # Initialize currency tracking
                                if currency not in balances['by_currency']:
                                    balances['by_currency'][currency] = {
                                        'owed_to_you': 0,
                                        'you_owe': 0
                                    }
                                
                                if amount > 0:
                                    balances['total_owed_to_you'] += amount
                                    balances['by_currency'][currency]['owed_to_you'] += amount
                                else:
                                    balances['total_you_owe'] += abs(amount)
                                    balances['by_currency'][currency]['you_owe'] += abs(amount)
                                
                                balances['by_friend'].append({
                                    'friend_id': friend.getId() if hasattr(friend, 'getId') else 0,
                                    'friend_name': f"{friend.getFirstName() if hasattr(friend, 'getFirstName') else ''} {friend.getLastName() if hasattr(friend, 'getLastName') else ''}".strip(),
                                    'amount': amount,
                                    'currency': currency
                                })
                            except Exception as balance_error:
                                logger.warning(f"Error processing friend balance: {balance_error}")
                                continue
                except Exception as friend_error:
                    logger.warning(f"Error processing friend: {friend_error}")
                    continue
            
            return Response({"result": balances}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return self.handle_splitwise_error(e)


# =============================================================================
# Group Management Views  
# =============================================================================

class GroupsV2View(BaseAPIView):
    """Enhanced groups management"""
    
    @is_authenticated()
    def get(self, request):
        """Get all groups with caching"""
        print("DEBUG: Groups endpoint called")
        try:
            utils = SplitwiseUtils(request.access_token)
            print("DEBUG: Getting groups from Splitwise API...")
            groups = utils.get_groups()
            print(f"DEBUG: Got groups: {type(groups)}, length: {len(groups) if groups else 'None'}")
            
            if groups:
                # Debug: Print group structure
                if groups:
                    print(f"DEBUG: Found {len(groups)} groups")
                    sample_group = groups[0]
                    print(f"DEBUG: Group type: {type(sample_group)}")
                    print(f"DEBUG: Group attributes: {[attr for attr in dir(sample_group) if not attr.startswith('_')]}")
                    try:
                        print(f"DEBUG: Group name: {sample_group.getName()}")
                        print(f"DEBUG: Group ID: {sample_group.getId()}")
                        if hasattr(sample_group, 'getMembers') and sample_group.getMembers():
                            member = sample_group.getMembers()[0]
                            print(f"DEBUG: Member type: {type(member)}")
                            print(f"DEBUG: Member attributes: {[attr for attr in dir(member) if not attr.startswith('_')]}")
                    except Exception as e:
                        print(f"DEBUG: Error accessing group properties: {e}")
                
                # Cache group data (safely)
                for group in groups:
                    try:
                        members_data = []
                        if hasattr(group, 'getMembers') and group.getMembers():
                            for member in group.getMembers():
                                try:
                                    # Safely extract member data without Picture objects
                                    member_data = {
                                        'id': getattr(member, 'getId', lambda: 0)(),
                                        'first_name': getattr(member, 'getFirstName', lambda: '')(),
                                        'last_name': getattr(member, 'getLastName', lambda: '')(),
                                        'email': getattr(member, 'getEmail', lambda: '')(),
                                    }
                                    members_data.append(member_data)
                                except Exception as member_error:
                                    print(f"DEBUG: Error processing member: {member_error}")
                                    continue
                        
                        SplitwiseGroup.objects.update_or_create(
                            group_id=str(group.getId() if hasattr(group, 'getId') else 0),
                            defaults={
                                'name': group.getName() if hasattr(group, 'getName') else '',
                                'type': getattr(group, 'getType', lambda: getattr(group, 'getGroupType', lambda: ''))(),
                                'members': members_data,
                                'invite_link': getattr(group, 'getInviteLink', lambda: '')(),
                                'avatar': '',  # Not available in SDK
                                'cover_photo': '',  # Not available in SDK
                            }
                        )
                    except Exception as cache_error:
                        print(f"DEBUG: Error caching group {group.getId() if hasattr(group, 'getId') else 'unknown'}: {cache_error}")
                        continue
                
                print("DEBUG: About to serialize groups...")
                try:
                    serializer = GroupSerializer(groups, many=True)
                    print("DEBUG: Serialization successful")
                    return Response({"result": serializer.data}, status=status.HTTP_200_OK)
                except Exception as serialize_error:
                    print(f"DEBUG: Serialization failed: {serialize_error}")
                    # Return simplified group data without serialization
                    simple_groups = []
                    for group in groups:
                        try:
                            simple_groups.append({
                                "id": group.getId() if hasattr(group, 'getId') else 0,
                                "name": group.getName() if hasattr(group, 'getName') else '',
                                "type": getattr(group, 'getType', lambda: '')(),
                            })
                        except Exception as simple_error:
                            print(f"DEBUG: Even simple serialization failed for group: {simple_error}")
                            simple_groups.append({"id": 0, "name": "Error loading group", "type": ""})
                    return Response({"result": simple_groups}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Failed to fetch groups"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            print(f"DEBUG: Exception in groups view: {e}")
            import traceback
            print(f"DEBUG: Traceback: {traceback.format_exc()}")
            return self.handle_splitwise_error(e)
    
    @is_authenticated()
    def post(self, request):
        """Create a new group"""
        try:
            utils = SplitwiseUtils(request.access_token)
            data = request.data
            
            name = data.get('name')
            group_type = data.get('type', 'apartment')
            members = data.get('members', [])
            
            if not name:
                return Response(
                    {"error": "Group name is required"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            group = utils.create_group(name, group_type, members)
            
            if group:
                # Cache the new group
                SplitwiseGroup.objects.update_or_create(
                    group_id=str(group.getId()),
                    defaults={
                        'name': group.getName(),
                        'type': group.getType(),
                        'members': [member.__dict__ for member in group.getMembers()],
                    }
                )
                
                serializer = GroupSerializer(group)
                return Response({"result": serializer.data}, status=status.HTTP_201_CREATED)
            else:
                return Response(
                    {"error": "Failed to create group"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)


class GroupDetailView(BaseAPIView):
    """Get detailed information about a specific group"""
    
    @is_authenticated()
    def get(self, request, group_id):
        try:
            utils = SplitwiseUtils(request.access_token)
            group = utils.get_group(int(group_id))
            
            if group:
                # Get group expenses
                expenses = utils.get_expenses(group_id=int(group_id), limit=100)
                
                serializer = GroupSerializer(group)
                group_data = serializer.data
                group_data['recent_expenses'] = ExpenseSerializer(expenses[:10], many=True).data if expenses else []
                group_data['total_expenses'] = len(expenses) if expenses else 0
                
                return Response({"result": group_data}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Group not found"}, 
                    status=status.HTTP_404_NOT_FOUND
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)
    
    @is_authenticated()
    def delete(self, request, group_id):
        """Delete a group"""
        try:
            utils = SplitwiseUtils(request.access_token)
            result = utils.delete_group(int(group_id))
            
            if result:
                # Remove from cache
                SplitwiseGroup.objects.filter(group_id=str(group_id)).delete()
                return Response({"result": "Group deleted successfully"}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Failed to delete group"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)


# =============================================================================
# Expense Management Views
# =============================================================================

class ExpensesV2View(BaseAPIView):
    """Enhanced expense management with filtering and pagination"""
    
    pagination_class = StandardResultsSetPagination
    
    @is_authenticated()
    def get(self, request):
        """Get expenses with advanced filtering"""
        print("DEBUG: Expenses endpoint called")
        try:
            utils = SplitwiseUtils(request.access_token)
            
            # Extract query parameters
            group_id = request.GET.get('group_id')
            friend_id = request.GET.get('friend_id')
            limit = int(request.GET.get('limit', 50))
            offset = int(request.GET.get('offset', 0))
            
            # Date filtering
            dated_after = request.GET.get('dated_after')
            dated_before = request.GET.get('dated_before')
            
            date_after = None
            date_before = None
            
            if dated_after:
                date_after = datetime.fromisoformat(dated_after.replace('Z', '+00:00'))
            if dated_before:
                date_before = datetime.fromisoformat(dated_before.replace('Z', '+00:00'))
            
            # Get expenses from Splitwise
            expenses = utils.get_expenses(
                group_id=int(group_id) if group_id else None,
                friend_id=int(friend_id) if friend_id else None,
                dated_after=date_after,
                dated_before=date_before,
                limit=limit,
                offset=offset
            )
            logger.info(f"Splitwise API response (expenses): {expenses}")
            
            if expenses:
                print(f"DEBUG: Found {len(expenses)} expenses")
                # TODO: Fix expense caching with proper Picture object handling
                # Temporarily disabled to avoid serialization issues
                
                serializer = ExpenseSerializer(expenses, many=True)
                # Log created_by for each expense
                for idx, expense in enumerate(serializer.data):
                    logger.info(f"Expense {idx} created_by: {expense.get('created_by')}")
                    if not expense.get('created_by'):
                        logger.warning(f"Expense {idx} missing created_by: {expense}")
                    else:
                        logger.info(f"Expense {idx} has created_by with keys: {expense.get('created_by').keys() if isinstance(expense.get('created_by'), dict) else 'not a dict'}")
                return Response({
                    "result": serializer.data,
                    "count": len(expenses),
                    "offset": offset,
                    "limit": limit
                }, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"result": [], "count": 0, "offset": offset, "limit": limit}, 
                    status=status.HTTP_200_OK
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)
    
    @is_authenticated()
    def post(self, request):
        """Create a new expense with enhanced options"""
        try:
            utils = SplitwiseUtils(request.access_token)
            data = request.data
            
            # Required fields
            cost = data.get('cost')
            description = data.get('description')
            
            if not cost or not description:
                return Response(
                    {"error": "Cost and description are required"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            # Optional fields
            group_id = data.get('group_id')
            currency_code = data.get('currency_code', 'INR')
            date = data.get('date')
            category_id = data.get('category_id')
            details = data.get('details')
            user_shares = data.get('user_shares', [])
            
            # Parse date if provided
            expense_date = None
            if date:
                expense_date = datetime.fromisoformat(date.replace('Z', '+00:00'))
            
            expense = utils.create_expense(
                cost=float(cost),
                description=description,
                group_id=group_id,
                user_share_mapping_list=user_shares,
                currency_code=currency_code,
                date=expense_date,
                category_id=int(category_id) if category_id else None,
                details=details
            )
            logger.info(f"Splitwise API response (created expense): {expense}")
            
            if expense:
                # Cache the new expense
                try:
                    category_name = ''
                    if hasattr(expense, 'getCategory') and expense.getCategory():
                        category = expense.getCategory()
                        if hasattr(category, 'getName'):
                            category_name = category.getName()
                    
                    users_data = []
                    if hasattr(expense, 'getUsers') and expense.getUsers():
                        for user in expense.getUsers():
                            if hasattr(user, '__dict__'):
                                users_data.append(user.__dict__)
                            
                    SplitwiseExpense.objects.update_or_create(
                        expense_id=str(expense.getId() if hasattr(expense, 'getId') else ''),
                        defaults={
                            'description': expense.getDescription() if hasattr(expense, 'getDescription') else '',
                            'currency_code': expense.getCurrencyCode() if hasattr(expense, 'getCurrencyCode') else 'INR',
                            'cost': Decimal(str(expense.getCost() if hasattr(expense, 'getCost') else 0)),
                            'date': self._parse_date_safely(expense.getDate() if hasattr(expense, 'getDate') else None),
                            'category': category_name,
                            'details': expense.getDetails() if hasattr(expense, 'getDetails') else '',
                            'payment': expense.getPayment() if hasattr(expense, 'getPayment') else False,
                            'users': users_data,
                            'raw_data': getattr(expense, '__dict__', {}),
                        }
                    )
                except Exception as e:
                    logger.warning(f"Error caching new expense: {e}")
                
                serializer = ExpenseSerializer(expense)
                logger.info(f"Expense created_by: {serializer.data.get('created_by')}")
                if not serializer.data.get('created_by'):
                    logger.warning(f"Expense missing created_by: {serializer.data}")
                return Response({"result": serializer.data}, status=status.HTTP_201_CREATED)
            else:
                return Response(
                    {"error": "Failed to create expense"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)


class GroupExpensesView(BaseAPIView):
    """Get expenses for a specific group"""
    
    @is_authenticated()
    def get(self, request, group_id):
        """Get all expenses for a specific group"""
        try:
            utils = SplitwiseUtils(request.access_token)
            
            # Extract query parameters
            limit = int(request.GET.get('limit', 50))
            offset = int(request.GET.get('offset', 0))
            
            # Date filtering
            dated_after = request.GET.get('dated_after')
            dated_before = request.GET.get('dated_before')
            
            date_after = None
            date_before = None
            
            if dated_after:
                date_after = datetime.fromisoformat(dated_after.replace('Z', '+00:00'))
            if dated_before:
                date_before = datetime.fromisoformat(dated_before.replace('Z', '+00:00'))
            
            # Get expenses for the specific group
            expenses = utils.get_expenses(
                group_id=int(group_id),
                dated_after=date_after,
                dated_before=date_before,
                limit=limit,
                offset=offset
            )
            
            if expenses:
                serializer = ExpenseSerializer(expenses, many=True)
                return Response({
                    "result": serializer.data,
                    "group_id": int(group_id),
                    "count": len(expenses),
                    "offset": offset,
                    "limit": limit
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "result": [], 
                    "group_id": int(group_id),
                    "count": 0, 
                    "offset": offset, 
                    "limit": limit
                }, status=status.HTTP_200_OK)
                
        except Exception as e:
            return self.handle_splitwise_error(e)


class ExpenseDetailView(BaseAPIView):
    """Get, update, or delete a specific expense"""
    
    @is_authenticated()
    def get(self, request, expense_id):
        try:
            utils = SplitwiseUtils(request.access_token)
            expense = utils.get_expense(int(expense_id))
            
            if expense:
                serializer = ExpenseSerializer(expense)
                return Response({"result": serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Expense not found"}, 
                    status=status.HTTP_404_NOT_FOUND
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)
    
    @is_authenticated()
    def put(self, request, expense_id):
        """Update an expense"""
        try:
            utils = SplitwiseUtils(request.access_token)
            data = request.data
            
            expense = utils.update_expense(int(expense_id), **data)
            
            if expense:
                serializer = ExpenseSerializer(expense)
                return Response({"result": serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Failed to update expense"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)
    
    @is_authenticated()
    def delete(self, request, expense_id):
        """Delete an expense"""
        try:
            utils = SplitwiseUtils(request.access_token)
            result = utils.delete_expense(int(expense_id))
            
            if result:
                # Remove from cache
                SplitwiseExpense.objects.filter(expense_id=str(expense_id)).update(
                    deleted_at=timezone.now()
                )
                return Response({"result": "Expense deleted successfully"}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Failed to delete expense"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)


# =============================================================================
# Friend Management Views
# =============================================================================

class FriendsV2View(BaseAPIView):
    """Enhanced friends management"""
    
    @is_authenticated()
    def get(self, request):
        """Get all friends"""
        try:
            utils = SplitwiseUtils(request.access_token)
            friends = utils.get_friends()
            
            if friends:
                serializer = FriendSerializer(friends, many=True)
                return Response({"result": serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"result": []}, 
                    status=status.HTTP_200_OK
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)
    
    @is_authenticated()
    def post(self, request):
        """Add a friend by email"""
        try:
            utils = SplitwiseUtils(request.access_token)
            email = request.data.get('email')
            
            if not email:
                return Response(
                    {"error": "Email is required"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            friend = utils.add_friend(email)
            
            if friend:
                serializer = FriendSerializer(friend)
                return Response({"result": serializer.data}, status=status.HTTP_201_CREATED)
            else:
                return Response(
                    {"error": "Failed to add friend"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)


class FriendDetailView(BaseAPIView):
    """Get or remove a specific friend"""
    
    @is_authenticated()
    def get(self, request, friend_id):
        try:
            utils = SplitwiseUtils(request.access_token)
            friend = utils.get_friend(int(friend_id))
            
            if friend:
                serializer = FriendSerializer(friend)
                return Response({"result": serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Friend not found"}, 
                    status=status.HTTP_404_NOT_FOUND
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)
    
    @is_authenticated()
    def delete(self, request, friend_id):
        """Remove a friend"""
        try:
            utils = SplitwiseUtils(request.access_token)
            result = utils.delete_friend(int(friend_id))
            
            if result:
                return Response({"result": "Friend removed successfully"}, status=status.HTTP_200_OK)
            else:
                return Response(
                    {"error": "Failed to remove friend"}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
                
        except Exception as e:
            return self.handle_splitwise_error(e)


# =============================================================================
# Analytics Views
# =============================================================================

class AnalyticsSummaryView(BaseAPIView):
    """Get analytics summary for user's expenses and balances"""
    
    @is_authenticated()
    def get(self, request):
        try:
            user_id = request.user.getId()
            
            # Get cached expense data for analytics
            expenses = SplitwiseExpense.objects.filter(
                users__icontains=str(user_id),
                deleted_at__isnull=True
            )
            
            # Calculate summary statistics
            total_expenses = expenses.count()
            total_amount = expenses.aggregate(Sum('cost'))['cost__sum'] or 0
            avg_expense = expenses.aggregate(Avg('cost'))['cost__avg'] or 0
            
            # Group by currency
            currency_breakdown = {}
            for expense in expenses:
                currency = expense.currency_code
                if currency not in currency_breakdown:
                    currency_breakdown[currency] = {'count': 0, 'total': 0}
                currency_breakdown[currency]['count'] += 1
                currency_breakdown[currency]['total'] += float(expense.cost)
            
            # Recent activity (last 30 days)
            recent_date = timezone.now() - timedelta(days=30)
            recent_expenses = expenses.filter(date__gte=recent_date).count()
            
            return Response({
                "result": {
                    "total_expenses": total_expenses,
                    "total_amount": float(total_amount),
                    "average_expense": float(avg_expense),
                    "currency_breakdown": currency_breakdown,
                    "recent_expenses_30d": recent_expenses,
                }
            }, status=status.HTTP_200_OK)
            
        except Exception as e:
            return self.handle_splitwise_error(e)


# =============================================================================
# Utility Views
# =============================================================================

class CurrenciesView(BaseAPIView):
    """Get supported currencies"""
    
    @is_authenticated()
    def get(self, request):
        try:
            utils = SplitwiseUtils(request.access_token)
            currencies = utils.get_currencies()
            
            return Response({"result": currencies}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return self.handle_splitwise_error(e)


class CategoriesView(BaseAPIView):
    """Get expense categories"""
    
    @is_authenticated()
    def get(self, request):
        try:
            utils = SplitwiseUtils(request.access_token)
            categories = utils.get_categories()
            
            if categories:
                # Import CategorySerializer here to avoid circular import
                from .serializers import CategorySerializer
                serializer = CategorySerializer(categories, many=True)
                return Response({"result": serializer.data}, status=status.HTTP_200_OK)
            else:
                return Response({"result": []}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return self.handle_splitwise_error(e)


class NotificationsView(BaseAPIView):
    """Get user notifications"""
    
    @is_authenticated()
    def get(self, request):
        try:
            utils = SplitwiseUtils(request.access_token)
            limit = int(request.GET.get('limit', 20))
            
            notifications = utils.get_notifications(limit=limit)
            
            return Response({"result": notifications}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return self.handle_splitwise_error(e)