import time
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, List, Any
from django.conf import settings
from django.core.cache import cache
from splitwise import Splitwise
from splitwise.expense import Expense
from splitwise.user import ExpenseUser
from splitwise.group import Group
from requests.exceptions import HTTPError, RequestException

CONSUMER_KEY = settings.SPLITWISE_CLIENT_ID
CONSUMER_SECRET = settings.SPLITWISE_CLIENT_SECRET

logger = logging.getLogger(__name__)


class SplitwiseRateLimitError(Exception):
    """Raised when rate limit is exceeded"""
    pass


class SplitwiseAPIError(Exception):
    """Raised when Splitwise API returns an error"""
    def __init__(self, message: str, status_code: int = None, response_data: Dict = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_data = response_data


class RateLimiter:
    """Simple rate limiter for Splitwise API calls"""
    
    def __init__(self, max_requests: int = 15, window_minutes: int = 1):
        self.max_requests = max_requests
        self.window_seconds = window_minutes * 60
        
    def can_make_request(self, user_id: str) -> bool:
        """Check if user can make a request"""
        cache_key = f"splitwise_rate_limit:{user_id}"
        requests = cache.get(cache_key, [])
        now = time.time()
        
        # Remove old requests outside the window
        requests = [req_time for req_time in requests if now - req_time < self.window_seconds]
        
        return len(requests) < self.max_requests
    
    def record_request(self, user_id: str):
        """Record a request for rate limiting"""
        cache_key = f"splitwise_rate_limit:{user_id}"
        requests = cache.get(cache_key, [])
        now = time.time()
        
        # Remove old requests and add new one
        requests = [req_time for req_time in requests if now - req_time < self.window_seconds]
        requests.append(now)
        
        # Cache for window duration + buffer
        cache.set(cache_key, requests, timeout=self.window_seconds + 60)


class SplitwiseUtils:
    """Enhanced Splitwise API wrapper with error handling and rate limiting"""
    
    def __init__(self, access_token: str, user_id: str = None):
        self._access_token = access_token
        self._user_id = user_id
        self._splitwise_obj = None
        self.rate_limiter = RateLimiter()

    def get_splitwise_obj(self):
        """Get or create Splitwise API object"""
        if self._splitwise_obj is None:
            self._splitwise_obj = Splitwise(CONSUMER_KEY, CONSUMER_SECRET, api_key=self._access_token)
        return self._splitwise_obj

    def _make_api_call(self, func, *args, **kwargs):
        """Make API call with rate limiting and error handling"""
        if self._user_id and not self.rate_limiter.can_make_request(self._user_id):
            raise SplitwiseRateLimitError("Rate limit exceeded. Please try again later.")
        
        try:
            if self._user_id:
                self.rate_limiter.record_request(self._user_id)
            
            result = func(*args, **kwargs)
            
            # Handle Splitwise SDK error tuple format
            if isinstance(result, tuple) and len(result) == 2:
                data, error = result
                if error is not None:
                    # Extract error details
                    error_msg = "Splitwise API error"
                    if hasattr(error, 'getErrors') and error.getErrors():
                        errors = error.getErrors()
                        if 'base' in errors and errors['base']:
                            error_msg = errors['base'][0]
                        else:
                            error_msg = str(errors)
                    logger.error(f"Splitwise API error: {error_msg}")
                    raise SplitwiseAPIError(error_msg)
                return data
                
            return result
            
        except HTTPError as e:
            status_code = e.response.status_code if e.response else None
            response_data = None
            
            try:
                response_data = e.response.json() if e.response else None
            except:
                pass
                
            error_msg = f"Splitwise API error: {str(e)}"
            if response_data and 'error' in response_data:
                error_msg = response_data['error']
                
            logger.error(f"Splitwise API error: {error_msg}, Status: {status_code}")
            raise SplitwiseAPIError(error_msg, status_code, response_data)
            
        except RequestException as e:
            logger.error(f"Splitwise request error: {str(e)}")
            raise SplitwiseAPIError(f"Request failed: {str(e)}")
            
        except Exception as e:
            logger.error(f"Unexpected Splitwise error: {str(e)}")
            raise SplitwiseAPIError(f"Unexpected error: {str(e)}")

    # User Operations
    def get_current_user(self):
        """Get current user information"""
        return self._make_api_call(self.get_splitwise_obj().getCurrentUser)

    def get_user(self, user_id: int):
        """Get specific user information"""
        return self._make_api_call(self.get_splitwise_obj().getUser, user_id)

    # Group Operations
    def get_groups(self):
        """Get all groups for the current user"""
        return self._make_api_call(self.get_splitwise_obj().getGroups)

    def get_group(self, group_id: int):
        """Get specific group details"""
        return self._make_api_call(self.get_splitwise_obj().getGroup, group_id)

    def create_group(self, name: str, group_type: str = "apartment", members: List[int] = None):
        """Create a new group"""
        group = Group()
        group.setName(name)
        group.setType(group_type)
        
        if members:
            group.setMembers(members)
            
        return self._make_api_call(self.get_splitwise_obj().createGroup, group)

    def delete_group(self, group_id: int):
        """Delete a group"""
        return self._make_api_call(self.get_splitwise_obj().deleteGroup, group_id)

    # Friend Operations
    def get_friends(self):
        """Get all friends for the current user"""
        return self._make_api_call(self.get_splitwise_obj().getFriends)

    def get_friend(self, friend_id: int):
        """Get specific friend details"""
        return self._make_api_call(self.get_splitwise_obj().getFriend, friend_id)

    def add_friend(self, email: str):
        """Add a friend by email"""
        return self._make_api_call(self.get_splitwise_obj().addFriend, email)

    def delete_friend(self, friend_id: int):
        """Remove a friend"""
        return self._make_api_call(self.get_splitwise_obj().deleteFriend, friend_id)

    # Expense Operations
    def get_expenses(self, group_id: int = None, friend_id: int = None, 
                    dated_after: datetime = None, dated_before: datetime = None,
                    limit: int = 50, offset: int = 0):
        """Get expenses with filters"""
        # The SDK method signature: getExpenses(offset, limit, group_id, friend_id, dated_after, dated_before, updated_after, updated_before, visible)
        return self._make_api_call(
            self.get_splitwise_obj().getExpenses,
            offset=offset,
            limit=limit,
            group_id=group_id,
            friend_id=friend_id,
            dated_after=dated_after.isoformat() if dated_after else None,
            dated_before=dated_before.isoformat() if dated_before else None
        )

    def get_expense(self, expense_id: int):
        """Get specific expense details"""
        return self._make_api_call(self.get_splitwise_obj().getExpense, expense_id)

    def create_expense(self, cost: float, description: str, group_id: str = None, 
                      user_share_mapping_list: List[Dict] = None, currency_code: str = "USD",
                      date: datetime = None, category_id: int = None, details: str = None):
        """Create a new expense with enhanced options"""
        expense = Expense()
        expense.setCost(cost)
        expense.setDescription(description)
        expense.setCurrencyCode(currency_code)
        
        if date:
            expense.setDate(date.strftime("%Y-%m-%d"))
        if category_id:
            expense.setCategoryId(category_id)
        if details:
            expense.setDetails(details)
        if group_id:
            expense.setGroupId(group_id)
            
        # Handle users - if no users specified, add current user
        if user_share_mapping_list:
            users = []
            for user_mapping in user_share_mapping_list:
                user = ExpenseUser()
                # Support both 'id' and 'user_id' keys for backward compatibility
                user_id = user_mapping.get("id") or user_mapping.get("user_id")
                if not user_id:
                    raise ValueError("user_id or id is required in user_shares")
                user.setId(user_id)
                user.setPaidShare(user_mapping.get("paid_share", 0))
                user.setOwedShare(user_mapping.get("owed_share", 0))
                users.append(user)
            expense.setUsers(users)
        else:
            # No users specified - add current user as the sole participant
            current_user = self._make_api_call(self.get_splitwise_obj().getCurrentUser)
            if current_user:
                user = ExpenseUser()
                user.setId(current_user.getId())
                user.setPaidShare(cost)  # User paid the full amount
                user.setOwedShare(cost)  # User owes the full amount (personal expense)
                expense.setUsers([user])
            else:
                raise ValueError("Could not get current user for expense creation")
        
        logger.info(f"Creating expense with cost={cost}, description={description}, group_id={group_id}")
        result = self._make_api_call(self.get_splitwise_obj().createExpense, expense)
        logger.info(f"Expense creation result: {type(result)} - {result}")
        return result

    def update_expense(self, expense_id: int, **kwargs):
        """Update an existing expense"""
        expense = Expense()
        expense.setId(expense_id)
        
        if "cost" in kwargs:
            expense.setCost(kwargs["cost"])
        if "description" in kwargs:
            expense.setDescription(kwargs["description"])
        if "currency_code" in kwargs:
            expense.setCurrencyCode(kwargs["currency_code"])
        if "date" in kwargs:
            expense.setDate(kwargs["date"].strftime("%Y-%m-%d"))
        if "category_id" in kwargs:
            expense.setCategoryId(kwargs["category_id"])
        if "details" in kwargs:
            expense.setDetails(kwargs["details"])
            
        return self._make_api_call(self.get_splitwise_obj().updateExpense, expense)

    def delete_expense(self, expense_id: int):
        """Delete an expense"""
        return self._make_api_call(self.get_splitwise_obj().deleteExpense, expense_id)

    # Utility Operations
    def get_currencies(self):
        """Get supported currencies"""
        return self._make_api_call(self.get_splitwise_obj().getCurrencies)

    def get_categories(self):
        """Get expense categories"""
        return self._make_api_call(self.get_splitwise_obj().getCategories)

    def get_notifications(self, limit=5):
        """
        Get notifications using direct HTTP request to bypass SDK bug.
        The Splitwise Python SDK has a bug where it expects a 'url' field
        in notification source data that isn't always present.
        """
        try:
            import requests
            import json
            
            # Make direct HTTP request to Splitwise API
            url = "https://secure.splitwise.com/api/v3.0/get_notifications"
            if limit:
                url += f"?limit={limit}"
            
            headers = {
                'Authorization': f'Bearer {self._access_token}',
                'Content-Type': 'application/json'
            }
            
            logger.info(f"Making direct API call to: {url}")
            response = requests.get(url, headers=headers)
            response.raise_for_status()
            
            data = response.json()
            logger.info(f"Notifications API response: {json.dumps(data, indent=2)}")
            
            # Return the notifications array or empty list if no notifications
            notifications = data.get('notifications', [])
            return notifications
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Direct notifications API request failed: {str(e)}")
            # Fallback to empty list if API call fails
            return []
        except Exception as e:
            logger.error(f"Unexpected error in get_notifications: {str(e)}")
            return []

    # Legacy method for backward compatibility
    def get_group_summary(self, group_id: int):
        """Get group summary (legacy method)"""
        return self.get_group(group_id)
