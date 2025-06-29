# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from django.db import models
from django.utils.translation import gettext_lazy as _

# Create your models here.


class TimeStampedModel(models.Model):

    created_at = models.DateTimeField(_("Created at"), auto_now_add=True)
    modified_at = models.DateTimeField(_("Modified at"), auto_now=True)

    class Meta:
        abstract = True


class SplitwiseUser(TimeStampedModel):
    """Store Splitwise user information and tokens"""
    
    splitwise_user_id = models.CharField(max_length=256, unique=True)
    email = models.EmailField()
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100, blank=True)
    picture = models.URLField(blank=True)
    access_token = models.TextField()
    refresh_token = models.TextField(blank=True)
    token_expires_at = models.DateTimeField(null=True)
    is_active = models.BooleanField(default=True)
    
    class Meta:
        db_table = 'splitwise_users'
        
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.email})"


class SplitwiseGroup(TimeStampedModel):
    """Cache Splitwise group information"""
    
    group_id = models.CharField(max_length=256, unique=True)
    name = models.CharField(max_length=200)
    type = models.CharField(max_length=50)  # apartment, house, trip, etc.
    members = models.JSONField()  # Array of member objects
    invite_link = models.URLField(blank=True)
    avatar = models.URLField(blank=True)
    cover_photo = models.URLField(blank=True)
    
    class Meta:
        db_table = 'splitwise_groups'
        
    def __str__(self):
        return self.name


class SplitwiseExpense(TimeStampedModel):
    """Store Splitwise expense data for analytics and caching"""
    
    expense_id = models.CharField(max_length=256, unique=True)
    group = models.ForeignKey(SplitwiseGroup, on_delete=models.CASCADE, null=True, blank=True)
    description = models.CharField(max_length=500)
    currency_code = models.CharField(max_length=3)
    cost = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField()
    category = models.CharField(max_length=100, blank=True)
    details = models.TextField(blank=True)
    payment = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    
    # Who paid and how much
    users = models.JSONField()  # Array of user share objects
    
    # Receipt and notes
    receipt = models.JSONField(blank=True, null=True)  # Receipt image URLs
    notes = models.TextField(blank=True)
    
    # Original Splitwise data for reference
    raw_data = models.JSONField(blank=True, null=True)
    
    class Meta:
        db_table = 'splitwise_expenses'
        indexes = [
            models.Index(fields=['date']),
            models.Index(fields=['group', 'date']),
            models.Index(fields=['expense_id']),
        ]
        
    def __str__(self):
        return f"{self.description} - {self.cost} {self.currency_code}"


class BalanceSnapshot(TimeStampedModel):
    """Store daily balance snapshots for analytics"""
    
    user = models.ForeignKey(SplitwiseUser, on_delete=models.CASCADE)
    friend_user_id = models.CharField(max_length=256)
    friend_name = models.CharField(max_length=200)
    currency_code = models.CharField(max_length=3)
    balance = models.DecimalField(max_digits=12, decimal_places=2)  # Positive = they owe me, Negative = I owe them
    snapshot_date = models.DateField()
    
    class Meta:
        db_table = 'balance_snapshots'
        unique_together = ['user', 'friend_user_id', 'currency_code', 'snapshot_date']
        indexes = [
            models.Index(fields=['user', 'snapshot_date']),
            models.Index(fields=['snapshot_date']),
        ]
        
    def __str__(self):
        return f"{self.user.first_name} - {self.friend_name}: {self.balance} {self.currency_code}"


class SplitwiseTransaction(TimeStampedModel):
    """Enhanced transaction model linking bank transactions to Splitwise expenses"""

    user = models.ForeignKey(SplitwiseUser, on_delete=models.CASCADE, null=True, blank=True)
    expense = models.ForeignKey(SplitwiseExpense, on_delete=models.CASCADE, null=True, blank=True)
    
    # Bank/source transaction details
    bank_transaction_id = models.CharField(max_length=256, null=True)
    bank_transaction_time = models.DateTimeField(null=True)
    bank_transaction_desc = models.CharField(max_length=256)
    transaction_amount = models.DecimalField(max_digits=8, decimal_places=2)
    
    # Legacy fields for backward compatibility
    splitwise_user_id = models.CharField(max_length=256)
    splitwise_transaction_id = models.CharField(max_length=256, null=True)
    splitwise_group_id = models.CharField(max_length=256)
    meta_data = models.JSONField(blank=True, null=True)
    remark = models.JSONField(blank=True, null=True)
    
    # Processing status
    PENDING = 'pending'
    PROCESSED = 'processed'
    FAILED = 'failed'
    STATUS_CHOICES = [
        (PENDING, 'Pending'),
        (PROCESSED, 'Processed'),
        (FAILED, 'Failed'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    error_message = models.TextField(blank=True)
    
    class Meta:
        db_table = 'splitwise_transactions'
        
    def __str__(self):
        return f"{self.bank_transaction_desc} - {self.transaction_amount}"
