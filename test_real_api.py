#!/usr/bin/env python
"""Test script to understand actual Splitwise SDK behavior"""

import os
import sys
sys.path.append('/code')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'splitwise_ext.settings')

import django
django.setup()

from splitwise import Splitwise
from django.conf import settings

def test_splitwise_with_real_token():
    """Test with a real access token to see actual API responses"""
    
    # Use the dev token from CLAUDE.md if available
    test_token = "mBegQMBVnywy08kdV6N3i205VxehkpqkbOn3Ba1e"
    
    print("Testing Splitwise SDK with real token...")
    
    try:
        # Initialize Splitwise object
        s = Splitwise(
            settings.SPLITWISE_CLIENT_ID,
            settings.SPLITWISE_CLIENT_SECRET,
            api_key=test_token
        )
        
        print("✓ Splitwise object created successfully")
        
        # Test getCurrentUser
        print("\n--- Testing getCurrentUser ---")
        try:
            user = s.getCurrentUser()
            if user:
                print(f"✓ User: {user.getFirstName()} {user.getLastName()}")
                print(f"  ID: {user.getId()}")
                print(f"  Email: {user.getEmail()}")
                print(f"  Available methods: {[m for m in dir(user) if not m.startswith('_')]}")
            else:
                print("✗ getCurrentUser returned None")
        except Exception as e:
            print(f"✗ getCurrentUser failed: {e}")
        
        # Test getGroups
        print("\n--- Testing getGroups ---")
        try:
            groups = s.getGroups()
            if groups:
                print(f"✓ Found {len(groups)} groups")
                for i, group in enumerate(groups[:2]):  # Test first 2 groups
                    print(f"  Group {i+1}: {group.getName()}")
                    print(f"    ID: {group.getId()}")
                    print(f"    Type: {group.getType()}")
                    print(f"    Members: {len(group.getMembers()) if group.getMembers() else 0}")
                    print(f"    Available methods: {[m for m in dir(group) if not m.startswith('_')]}")
                    if group.getMembers():
                        member = group.getMembers()[0]
                        print(f"    Sample member methods: {[m for m in dir(member) if not m.startswith('_')]}")
                    break
            else:
                print("✗ getGroups returned None or empty")
        except Exception as e:
            print(f"✗ getGroups failed: {e}")
        
        # Test getExpenses with parameters
        print("\n--- Testing getExpenses ---")
        try:
            # Test with no parameters first
            expenses = s.getExpenses()
            if expenses:
                print(f"✓ Found {len(expenses)} expenses (no parameters)")
                expense = expenses[0]
                print(f"  Sample expense: {expense.getDescription()}")
                print(f"    Cost: {expense.getCost()}")
                print(f"    Currency: {expense.getCurrencyCode()}")
                print(f"    Date: {expense.getDate()}")
                print(f"    Available methods: {[m for m in dir(expense) if not m.startswith('_')]}")
                
                # Test expense users
                if expense.getUsers():
                    user = expense.getUsers()[0]
                    print(f"    Sample user methods: {[m for m in dir(user) if not m.startswith('_')]}")
            else:
                print("✗ getExpenses returned None or empty")
                
            # Test with limit parameter
            print("\n  Testing getExpenses with limit=5...")
            limited_expenses = s.getExpenses(limit=5)
            if limited_expenses:
                print(f"✓ Found {len(limited_expenses)} expenses (limit=5)")
            else:
                print("✗ getExpenses with limit failed")
                
        except Exception as e:
            print(f"✗ getExpenses failed: {e}")
        
        # Test getFriends
        print("\n--- Testing getFriends ---")
        try:
            friends = s.getFriends()
            if friends:
                print(f"✓ Found {len(friends)} friends")
                if friends:
                    friend = friends[0]
                    print(f"  Sample friend: {friend.getFirstName()} {friend.getLastName()}")
                    print(f"    Available methods: {[m for m in dir(friend) if not m.startswith('_')]}")
            else:
                print("✗ getFriends returned None or empty")
        except Exception as e:
            print(f"✗ getFriends failed: {e}")
            
        # Test method signatures
        print("\n--- Testing method signatures ---")
        try:
            import inspect
            print(f"getExpenses signature: {inspect.signature(s.getExpenses)}")
        except Exception as e:
            print(f"Could not get signature: {e}")
        
    except Exception as e:
        print(f"✗ Failed to initialize Splitwise: {e}")
        print(f"Error type: {type(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_splitwise_with_real_token()