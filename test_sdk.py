#!/usr/bin/env python
import os
import sys
sys.path.append('/code')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'splitwise_ext.settings')

import django
django.setup()

from splitwise import Splitwise
from splitwise.group import Group
from splitwise.expense import Expense
from splitwise.user import ExpenseUser

# Test what methods are actually available
group = Group()
print("Available Group methods:")
print([method for method in dir(group) if not method.startswith('_')])

expense = Expense()
print("\nAvailable Expense methods:")
print([method for method in dir(expense) if not method.startswith('_')])

user = ExpenseUser()
print("\nAvailable ExpenseUser methods:")
print([method for method in dir(user) if not method.startswith('_')])