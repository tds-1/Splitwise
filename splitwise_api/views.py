import csv
import os
from io import StringIO
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from requests_oauthlib import OAuth2Session
from rest_framework import status
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from splitwise_api.decorators import is_authenticated
from splitwise_api.openai import OpenAIAPI
from splitwise_api.pdf_utility import PdfUtils

from .models import SplitwiseTransaction
from .serializers import (
    ExpenseSerializer,
    FriendSerializer,
    GroupSerializer,
    SplitwiseTransactionSerializer,
    UserSerializer,
)

CLIENT_ID = settings.SPLITWISE_CLIENT_ID
CLIENT_SECRET = settings.SPLITWISE_CLIENT_SECRET
REDIRECT_URI = f"{settings.API_HOST}/splitwise/callback"
AUTHORIZATION_BASE_URL = "https://secure.splitwise.com/oauth/authorize"
TOKEN_URL = "https://secure.splitwise.com/oauth/token"


class JsonResponse(HttpResponse):
    def __init__(self, data, **kwargs):
        content = JSONRenderer().render(data, renderer_context={"indent": 4})
        kwargs["content_type"] = "application/json"
        super(JsonResponse, self).__init__(content, **kwargs)


class SplitwiseAuthView(APIView):
    def get(self, request):

        splitwise = OAuth2Session(CLIENT_ID, redirect_uri=REDIRECT_URI)
        authorization_url, state = splitwise.authorization_url(AUTHORIZATION_BASE_URL)
        request.session["oauth_state"] = state
        return HttpResponseRedirect(authorization_url)


class SplitwiseCallbackView(APIView):
    def get(self, request):
        code = request.GET.get("code")
        state = request.GET.get("state")
        stored_state = request.session.get("oauth_state")

        if not state or not stored_state or state != stored_state:
            return Response({"error": "Invalid state"}, status=status.HTTP_400_BAD_REQUEST)

        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": REDIRECT_URI,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
        }

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
        }

        response = requests.post(TOKEN_URL, data=urlencode(data), headers=headers)
        if response.status_code == 200:
            token_data = response.json()
            access_token = token_data["access_token"]
            if access_token:
                return HttpResponseRedirect(
                    f"{settings.WEB_HOST}/set_auth_token?access_token={access_token}"
                )
            else:
                return Response(
                    {"error": "Failed to fetch user info"}, status=status.HTTP_400_BAD_REQUEST
                )
        else:
            return Response(
                {"error": "Failed to fetch access token"}, status=status.HTTP_400_BAD_REQUEST
            )


class UserInfoView(APIView):
    @is_authenticated()
    def get(self, request):
        splitwise_obj = request.splitwise_obj
        user_info = splitwise_obj.get_current_user()
        if user_info:
            serializer = UserSerializer(user_info)
            return Response({"result": serializer.data}, status=status.HTTP_200_OK)
        else:
            return Response(
                {"error": "Failed to fetch user info"}, status=status.HTTP_400_BAD_REQUEST
            )


class LogoutView(APIView):
    @is_authenticated()
    def get(self, request):
        if "access_token" in request.session:
            del request.session["access_token"]
            return Response(
                {"detail": "You have been logged out successfully."}, status=status.HTTP_200_OK
            )
        else:
            return Response(
                {"detail": "You were not logged in."}, status=status.HTTP_400_BAD_REQUEST
            )


class UserGroupsInfoView(APIView):
    @is_authenticated()
    def get(self, request):
        splitwise_obj = request.splitwise_obj
        group_info = splitwise_obj.get_groups()
        if group_info:
            serializer = GroupSerializer(group_info, many=True)
            return Response({"result": serializer.data}, status=status.HTTP_200_OK)
        else:
            return Response(
                {"error": "Failed to fetch user group info"}, status=status.HTTP_400_BAD_REQUEST
            )


def process_batch(batch):
    PROMPT = """
Extract the following information from the given CSV file, include all the transactions in the list. Output should be strictly a JSON list:
{
"transactions": [{
"bank_transaction_id": "back transaction id",
"bank_transaction_time": "bank transaction time (must be in YYYY-MM-DD HH:MM[:ss[.uuuuuu]][TZ] format.)",
"transaction_amount": "transaction amount, it should be decimal value only",
"bank_transaction_description": "bank transaction description",
"remark": "remark"
},
{
"bank_transaction_id": "PAYTM13212AD",
"bank_transaction_time": "2022-01-01 12:00:00",
"transaction_amount": 1000.31,
"bank_transaction_description": "bank transaction description",
"remark": "remark"
}]
}"""
    formatted_rows = OpenAIAPI().generate_extracted_info(prompt=PROMPT, content=str(batch))[
        "response"
    ]["transactions"]
    return formatted_rows


def process_transaction(row, user_id):
    bank_transaction_id = row["bank_transaction_id"]
    bank_transaction_time = row["bank_transaction_time"]
    transaction_amount = row["transaction_amount"]
    bank_transaction_desc = row["bank_transaction_description"]
    remark = row["remark"]

    existing_transactions = SplitwiseTransaction.objects.filter(
        bank_transaction_id=bank_transaction_id,
        bank_transaction_time=bank_transaction_time,
        transaction_amount=transaction_amount,
    )
    if existing_transactions.exists():
        data = SplitwiseTransactionSerializer(existing_transactions.last()).data
        data["existing_transaction"] = existing_transactions.filter(
            splitwise_transaction_id__isnull=False
        ).exists()
        return data

    obj, _ = SplitwiseTransaction.objects.get_or_create(
        bank_transaction_time=bank_transaction_time,
        bank_transaction_desc=bank_transaction_desc,
        bank_transaction_id=bank_transaction_id,
        transaction_amount=transaction_amount,
        splitwise_user_id=user_id,
        remark=remark,
    )
    return SplitwiseTransactionSerializer(obj).data


class UploadFileView(APIView):
    @is_authenticated()
    def post(self, request):
        file = request.FILES["file"]
        file_extension = os.path.splitext(file.name)[1].lower()

        if file_extension == ".csv":
            transactions = self.process_csv(file, request.user.getId())
        elif file_extension == ".pdf":
            transactions = self.process_pdf(file, request.user.getId())
        else:
            return Response(
                {"error": "Unsupported file format"}, status=status.HTTP_400_BAD_REQUEST
            )

        return Response({"result": transactions}, status=status.HTTP_200_OK)

    def process_csv(self, csv_file, user_id):
        csv_content = csv_file.read().decode("UTF-8")
        data = StringIO(csv_content)
        reader = csv.reader(data)
        rows = list(reader)

        return self.process_rows(rows, user_id)

    def process_pdf(self, pdf_file, user_id):
        pdf_content = pdf_file.read()
        pdf_utils = PdfUtils()
        extracted_text, pdf_list = pdf_utils.extract_text_from_pdf(pdf_content)

        transactions = self.process_rows(pdf_list, user_id)

        return transactions

    def process_rows(self, rows, user_id):
        BATCH_SIZE = 50
        transactions = []

        for i in range(0, len(rows), BATCH_SIZE):
            batch = rows[i : i + BATCH_SIZE]
            formatted_batch = process_batch(batch)
            for row in formatted_batch:
                transaction = process_transaction(row, user_id)
                transactions.append(transaction)

        return transactions


class GetTransactions(APIView):
    def get(self, request):
        user_id = request.GET.get("user_id")

        transactions = SplitwiseTransaction.objects.filter(splitwise_user_id=user_id)
        serializer = SplitwiseTransactionSerializer(transactions, many=True)
        return JsonResponse(serializer.data)


class UserFriendsInfoView(APIView):
    @is_authenticated()
    def get(self, request):
        splitwise_obj = request.splitwise_obj
        friends_info = splitwise_obj.get_friends()
        if friends_info:
            serializer = FriendSerializer(friends_info, many=True)
            return Response({"result": serializer.data}, status=status.HTTP_200_OK)
        else:
            return Response(
                {"error": "Failed to fetch user group info"}, status=status.HTTP_400_BAD_REQUEST
            )


class CreateSingleTransaction(APIView):
    @is_authenticated()
    def post(self, request):
        user_id = request.user.getId()
        splitwise_obj = request.splitwise_obj
        transaction = request.data
        users = transaction["users"]
        if request.data.get("include_self"):
            users.append(request.user.id)
        
        # Calculate exact split amounts
        total_cost = float(transaction["cost"])
        num_users = len(users)
        per_head_share = round(total_cost / num_users, 2)
        
        # Calculate the remainder to adjust the last user's share
        total_calculated = per_head_share * num_users
        adjustment = round(total_cost - total_calculated, 2)
        
        user_share_mapping_list = []
        non_payer_users = [u for u in users if u != request.user.id]
        actual_total_amount = 0
        # Add shares for non-paying users
        for idx, user in enumerate(non_payer_users):
            # Apply adjustment to the last non-payer user
            owed_amount = per_head_share
            if idx == len(non_payer_users) - 1 and adjustment != 0 and request.data.get("include_self"):
                owed_amount = round(per_head_share + adjustment, 2)
            
            user_share_mapping_list.append(
                {
                    "id": user,
                    "paid_share": 0,
                    "owed_share": owed_amount,
                }
            )
            actual_total_amount += owed_amount
        
        # Add the payer's share
        payer_owed_share = per_head_share if request.data.get("include_self") else 0
        # If payer is included and there are no other users to adjust, adjust payer's share
        if request.data.get("include_self") and len(non_payer_users) == 0 and adjustment != 0:
            payer_owed_share = round(per_head_share + adjustment, 2)
        actual_total_amount += payer_owed_share
        user_share_mapping_list.append(
            {
                "id": request.user.id,
                "paid_share": total_cost,
                "owed_share": payer_owed_share,
            }
        )

        obj, error = splitwise_obj.create_expense(
            actual_total_amount, transaction["title"], transaction["groupId"], user_share_mapping_list
        )
        if obj:
            obj, _ = SplitwiseTransaction.objects.get_or_create(
                bank_transaction_desc=transaction["title"],
                splitwise_group_id=transaction["groupId"],
                transaction_amount=total_cost,
                splitwise_user_id=user_id,
                splitwise_transaction_id=obj.id,
                meta_data=user_share_mapping_list,
            )
            return Response(
                {"result": {"transaction": transaction, "success": True, "description": ""}},
                status=status.HTTP_200_OK,
            )
        if error:
            return Response(
                {"result": {"transaction": transaction, "success": False, "errors": error.errors}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {"result": {"transaction": transaction, "success": True, "description": ""}},
            status=status.HTTP_200_OK,
        )


class CreateBulkTransactions(APIView):
    @is_authenticated()
    def post(self, request):
        splitwise_obj = request.splitwise_obj
        data = request.data
        transactions = data["transactions"]
        result = {
            "errors": [],
            "success": [],
        }
        for transaction in transactions:
            total_cost = float(transaction["transactionDetails"]["transaction_amount"])
            title = transaction["transactionDetails"]["bank_transaction_desc"]
            group_id = transaction["group"]
            user_share_mapping_list = []
            users = transaction["users"]
            users.append(request.user.id)
            
            # Calculate exact split amounts
            num_users = len(users)
            per_head_share = round(total_cost / num_users, 2)
            
            # Calculate the remainder to adjust the last user's share
            total_calculated = per_head_share * num_users
            adjustment = round(total_cost - total_calculated, 2)
            
            # Build user share mapping
            for idx, user in enumerate(users):
                paid_share = 0
                owed_amount = per_head_share
                
                # Apply adjustment to the last user
                if idx == num_users - 1 and adjustment != 0:
                    owed_amount = round(per_head_share + adjustment, 2)
                
                # Set paid_share for the payer
                if request.user.id == user:
                    paid_share = total_cost
                    
                user_share_mapping_list.append(
                    {
                        "id": user,
                        "paid_share": paid_share,
                        "owed_share": owed_amount,
                    }
                )
            obj, error = splitwise_obj.create_expense(
                total_cost, title, group_id, user_share_mapping_list
            )
            if obj:
                splitwise_transaction_id = obj.id
                bank_transaction_id = transaction["transactionDetails"]["bank_transaction_id"]
                obj = SplitwiseTransaction.objects.filter(
                    bank_transaction_id=bank_transaction_id
                ).last()
                obj.splitwise_transaction_id = splitwise_transaction_id
                obj.meta_data = user_share_mapping_list
                obj.save()

                splitwise_transaction_id
                result["success"].append(
                    {"transaction": transaction, "success": True, "description": ""}
                )
            if error:
                result["errors"].append(
                    {"transaction": transaction, "success": False, "errors": error.errors}
                )
            if not object and not error:
                result["errors"].append(
                    {
                        "transaction": transaction,
                        "success": False,
                        "errors": "Unknown reason, contact Admin",
                    }
                )

        return Response({"result": result}, status=status.HTTP_200_OK)
