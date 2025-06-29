from rest_framework import serializers
from splitwise_api.models import SplitwiseTransaction


class UserSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        picture = {}
        try:
            pic_obj = obj.getPicture() if hasattr(obj, 'getPicture') and callable(obj.getPicture) else None
            if pic_obj:
                picture = {
                    "medium": getattr(pic_obj, 'medium', ''),
                    "small": getattr(pic_obj, 'small', ''),
                    "large": getattr(pic_obj, 'large', ''),
                }
        except Exception as e:
            picture = {}
            
        # Safely get each field with proper callable checks
        try:
            user_id = obj.getId() if hasattr(obj, 'getId') and callable(obj.getId) else 0
        except:
            user_id = 0
            
        try:
            first_name = obj.getFirstName() if hasattr(obj, 'getFirstName') and callable(obj.getFirstName) else ''
        except:
            first_name = ''
            
        try:
            last_name = obj.getLastName() if hasattr(obj, 'getLastName') and callable(obj.getLastName) else ''
        except:
            last_name = ''
            
        try:
            email = obj.getEmail() if hasattr(obj, 'getEmail') and callable(obj.getEmail) else ''
        except:
            email = ''
            
        try:
            registration_status = obj.getRegistrationStatus() if hasattr(obj, 'getRegistrationStatus') and callable(obj.getRegistrationStatus) else ''
        except:
            registration_status = ''
            
        try:
            default_currency = obj.getDefaultCurrency() if hasattr(obj, 'getDefaultCurrency') and callable(obj.getDefaultCurrency) else 'INR'
        except:
            default_currency = 'INR'
            
        try:
            locale = obj.getLocale() if hasattr(obj, 'getLocale') and callable(obj.getLocale) else 'en'
        except:
            locale = 'en'
            
        try:
            date_format = obj.getDateFormat() if hasattr(obj, 'getDateFormat') and callable(obj.getDateFormat) else 'MM/DD/YYYY'
        except:
            date_format = 'MM/DD/YYYY'
            
        try:
            default_group_id = obj.getDefaultGroupId() if hasattr(obj, 'getDefaultGroupId') and callable(obj.getDefaultGroupId) else -1
        except:
            default_group_id = -1
            
        return {
            "id": user_id,
            "first_name": first_name,
            "last_name": last_name,
            "email": email,
            "registration_status": registration_status,
            "picture": picture,
            "default_currency": default_currency,
            "locale": locale,
            "date_format": date_format,
            "default_group_id": default_group_id,
        }


class BalanceSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "currency_code": obj.getCurrencyCode() if hasattr(obj, 'getCurrencyCode') else 'INR',
            "amount": obj.getAmount() if hasattr(obj, 'getAmount') else '0',
        }


class FriendSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        picture = {}
        try:
            pic_obj = obj.getPicture() if hasattr(obj, 'getPicture') else None
            if pic_obj:
                picture = {
                    "medium": getattr(pic_obj, 'medium', ''),
                    "small": getattr(pic_obj, 'small', ''),
                    "large": getattr(pic_obj, 'large', ''),
                }
        except:
            picture = {}
            
        balances = []
        try:
            if hasattr(obj, 'getBalances') and obj.getBalances():
                balances = BalanceSerializer(obj.getBalances(), many=True).data
        except:
            balances = []
            
        return {
            "id": obj.getId() if hasattr(obj, 'getId') else 0,
            "first_name": obj.getFirstName() if hasattr(obj, 'getFirstName') else '',
            "last_name": obj.getLastName() if hasattr(obj, 'getLastName') else '',
            "email": obj.getEmail() if hasattr(obj, 'getEmail') else '',
            "registration_status": obj.getRegistrationStatus() if hasattr(obj, 'getRegistrationStatus') else '',
            "picture": picture,
            "balances": balances,
        }


class DebtSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "from_user": obj.getFromUser() if hasattr(obj, 'getFromUser') else 0,
            "to_user": obj.getToUser() if hasattr(obj, 'getToUser') else 0,
            "amount": obj.getAmount() if hasattr(obj, 'getAmount') else '0',
            "currency_code": obj.getCurrencyCode() if hasattr(obj, 'getCurrencyCode') else 'INR',
        }


class GroupSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        members = []
        try:
            if hasattr(obj, 'getMembers') and obj.getMembers():
                members = FriendSerializer(obj.getMembers(), many=True).data
        except:
            members = []
            
        simplified_debts = []
        try:
            if hasattr(obj, 'getSimplifiedDebts') and obj.getSimplifiedDebts():
                simplified_debts = DebtSerializer(obj.getSimplifiedDebts(), many=True).data
        except:
            simplified_debts = []

        return {
            "id": obj.getId() if hasattr(obj, 'getId') else 0,
            "name": obj.getName() if hasattr(obj, 'getName') else '',
            "updated_at": obj.getUpdatedAt() if hasattr(obj, 'getUpdatedAt') else '',
            "whiteboard": obj.getWhiteBoard() if hasattr(obj, 'getWhiteBoard') else '',
            "simplified_by_default": obj.isSimplifiedByDefault() if hasattr(obj, 'isSimplifiedByDefault') else False,
            "members": members,
            "type": obj.getType() if hasattr(obj, 'getType') else '',
            "group_type": obj.getGroupType() if hasattr(obj, 'getGroupType') else '',
            "simplified_debts": simplified_debts,
            "invite_link": obj.getInviteLink() if hasattr(obj, 'getInviteLink') else '',
        }


class CategorySerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "subcategories": CategorySerializer(obj.getSubcategories(), many=True).data,
            "id": obj.getId(),
            "name": obj.getName(),
        }


class CurrencySerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "code": obj.getCode(),
            "unit": obj.getUnit(),
        }




class ExpenseUserSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        picture = {}
        try:
            pic_obj = obj.getPicture() if hasattr(obj, 'getPicture') else None
            if pic_obj:
                picture = {
                    "medium": getattr(pic_obj, 'medium', ''),
                    "small": getattr(pic_obj, 'small', ''),
                    "large": getattr(pic_obj, 'large', ''),
                }
        except:
            picture = {}
            
        return {
            "id": obj.getId() if hasattr(obj, 'getId') else 0,
            "first_name": obj.getFirstName() if hasattr(obj, 'getFirstName') else '',
            "last_name": obj.getLastName() if hasattr(obj, 'getLastName') else '',
            "email": obj.getEmail() if hasattr(obj, 'getEmail') else '',
            "registration_status": obj.getRegistrationStatus() if hasattr(obj, 'getRegistrationStatus') else '',
            "picture": picture,
            "paid_share": obj.getPaidShare() if hasattr(obj, 'getPaidShare') else '0',
            "owed_share": obj.getOwedShare() if hasattr(obj, 'getOwedShare') else '0',
            "net_balance": obj.getNetBalance() if hasattr(obj, 'getNetBalance') else '0',
        }


class ExpenseSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        # Safely get created_by user
        created_by_raw = obj.getCreatedBy() if hasattr(obj, 'getCreatedBy') else None
        
        created_by = {}
        if created_by_raw:
            # Check if it's already a dictionary or an object
            if isinstance(created_by_raw, dict):
                # It's already a dictionary, format it properly
                picture = {}
                if 'picture' in created_by_raw and created_by_raw['picture']:
                    pic_obj = created_by_raw['picture']
                    if hasattr(pic_obj, 'medium'):
                        picture = {
                            "medium": getattr(pic_obj, 'medium', ''),
                            "small": getattr(pic_obj, 'small', ''),
                            "large": getattr(pic_obj, 'large', ''),
                        }
                    elif hasattr(pic_obj, '__dict__'):
                        # Try to get attributes from the object
                        pic_dict = pic_obj.__dict__
                        picture = {
                            "medium": pic_dict.get('medium', ''),
                            "small": pic_dict.get('small', ''),
                            "large": pic_dict.get('large', ''),
                        }
                
                created_by = {
                    "id": created_by_raw.get('id', 0),
                    "first_name": created_by_raw.get('first_name', ''),
                    "last_name": created_by_raw.get('last_name', ''),
                    "email": created_by_raw.get('email', ''),
                    "registration_status": created_by_raw.get('registration_status', ''),
                    "picture": picture,
                    "default_currency": created_by_raw.get('default_currency', 'INR'),
                    "locale": created_by_raw.get('locale', 'en'),
                    "date_format": created_by_raw.get('date_format', 'MM/DD/YYYY'),
                    "default_group_id": created_by_raw.get('default_group_id', -1),
                }
            else:
                # It's an object, use the UserSerializer
                try:
                    created_by = UserSerializer(created_by_raw).data
                except Exception as e:
                    # Log the error but don't break the response
                    print(f"Error serializing created_by user: {e}")
                    created_by = {}
            
        # Safely get category
        category = {}
        try:
            if hasattr(obj, 'getCategory') and obj.getCategory():
                cat_obj = obj.getCategory()
                category = {
                    "id": getattr(cat_obj, 'getId', lambda: 0)(),
                    "name": getattr(cat_obj, 'getName', lambda: '')(),
                }
        except:
            category = {}
            
        # Safely get users
        users = []
        try:
            if hasattr(obj, 'getUsers') and obj.getUsers():
                users = ExpenseUserSerializer(obj.getUsers(), many=True).data
        except:
            users = []
            
        # Safely get group information
        group = {}
        try:
            if hasattr(obj, 'getGroup') and obj.getGroup():
                group_obj = obj.getGroup()
                group = {
                    "id": getattr(group_obj, 'getId', lambda: 0)(),
                    "name": getattr(group_obj, 'getName', lambda: '')(),
                    "type": getattr(group_obj, 'getType', lambda: '')(),
                    "group_type": getattr(group_obj, 'getGroupType', lambda: '')(),
                }
            elif hasattr(obj, 'getGroupId') and obj.getGroupId() and obj.getGroupId() != 0:
                # If we have a group_id but no group object, create a minimal group object
                group = {
                    "id": obj.getGroupId(),
                    "name": f"Group {obj.getGroupId()}",
                    "type": "group",
                    "group_type": "apartment",
                }
        except:
            group = {}
        
        return {
            "id": obj.getId() if hasattr(obj, 'getId') else 0,
            "group_id": obj.getGroupId() if hasattr(obj, 'getGroupId') else 0,
            "group": group,
            "description": obj.getDescription() if hasattr(obj, 'getDescription') else '',
            "cost": obj.getCost() if hasattr(obj, 'getCost') else '0',
            "currency_code": obj.getCurrencyCode() if hasattr(obj, 'getCurrencyCode') else 'INR',
            "date": obj.getDate() if hasattr(obj, 'getDate') else '',
            "details": obj.getDetails() if hasattr(obj, 'getDetails') else '',
            "payment": obj.getPayment() if hasattr(obj, 'getPayment') else False,
            "created_by": created_by,
            "category": category,
            "users": users,
            "created_at": obj.getCreatedAt() if hasattr(obj, 'getCreatedAt') else '',
            "updated_at": obj.getUpdatedAt() if hasattr(obj, 'getUpdatedAt') else '',
        }


class PictureSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "small": obj.getSmall(),
            "medium": obj.getMedium(),
            "large": obj.getLarge(),
        }


class ReceiptSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "original": obj.getOriginal(),
            "large": obj.getLarge(),
        }


class CommentSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "id": obj.getId(),
            "content": obj.getContent(),
            "comment_type": obj.getCommentType(),
            "relation_type": obj.getRelationType(),
            "relation_id": obj.getRelationId(),
            "created_at": obj.getCreatedAt(),
            "deleted_at": obj.getDeletedAt(),
            "user": UserSerializer(obj.getUser()).data,
        }


class SourceSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "id": obj.getId(),
            "type": obj.getType(),
            "url": obj.getUrl(),
        }


class NotificationSerializer(serializers.BaseSerializer):
    def to_representation(self, obj):
        return {
            "id": obj.getId(),
            "content": obj.getContent(),
            "image_shape": obj.getImageShape(),
            "image_type": obj.getImageType(),
            "source": SourceSerializer(obj.source).data,
            "created_at": obj.getCreatedAt(),
            "created_by": obj.getCreatedBy(),
        }

class SplitwiseTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = SplitwiseTransaction
        fields = ('id', 'splitwise_user_id', 'bank_transaction_id', 'bank_transaction_time',
                  'bank_transaction_desc', 'transaction_amount', 'splitwise_transaction_id',
                  'splitwise_group_id', 'remark')