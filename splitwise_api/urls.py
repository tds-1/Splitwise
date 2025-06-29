from django.urls import path

from . import views
from .views_v2 import (
    # User Management
    UserInfoV2View,
    UserBalancesView,
    
    # Group Management
    GroupsV2View,
    GroupDetailView,
    
    # Expense Management
    ExpensesV2View,
    ExpenseDetailView,
    GroupExpensesView,
    
    # Friend Management
    FriendsV2View,
    FriendDetailView,
    
    # Analytics
    AnalyticsSummaryView,
    
    # Utilities
    CurrenciesView,
    CategoriesView,
    NotificationsView,
)

urlpatterns = [
    # API v2 endpoints
    
    # User endpoints
    path('v2/user/', UserInfoV2View.as_view(), name='user_info_v2'),
    path('v2/user/balances/', UserBalancesView.as_view(), name='user_balances'),
    
    # Group endpoints
    path('v2/groups/', GroupsV2View.as_view(), name='groups_v2'),
    path('v2/groups/<int:group_id>/', GroupDetailView.as_view(), name='group_detail'),
    
    # Expense endpoints
    path('v2/expenses/', ExpensesV2View.as_view(), name='expenses_v2'),
    path('v2/expenses/<int:expense_id>/', ExpenseDetailView.as_view(), name='expense_detail'),
    path('v2/groups/<int:group_id>/expenses/', GroupExpensesView.as_view(), name='group_expenses'),
    
    # Friend endpoints
    path('v2/friends/', FriendsV2View.as_view(), name='friends_v2'),
    path('v2/friends/<int:friend_id>/', FriendDetailView.as_view(), name='friend_detail'),
    
    # Analytics endpoints
    path('v2/analytics/summary/', AnalyticsSummaryView.as_view(), name='analytics_summary'),
    
    # Utility endpoints
    path('v2/currencies/', CurrenciesView.as_view(), name='currencies'),
    path('v2/categories/', CategoriesView.as_view(), name='categories'),
    path('v2/notifications/', NotificationsView.as_view(), name='notifications'),
]
