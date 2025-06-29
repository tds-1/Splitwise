from functools import wraps
import logging

from splitwise_api.exceptions import AuthenticationError
from splitwise_api.utils import SplitwiseUtils

logger = logging.getLogger(__name__)

def is_authenticated():
    def wrap(f):
        @wraps(f)
        def wrapped_f(*args, **kwargs):

            request = args[0].request  # args[0] is the instance of view class
            # Try multiple ways to get the access token
            access_token = (
                request.headers.get("access_token") or 
                request.headers.get("access-token") or
                request.META.get("HTTP_ACCESS_TOKEN") or
                request.META.get("HTTP_ACCESS-TOKEN")
            )

            logger.info(f"Authentication attempt with token: {access_token[:10] if access_token else 'None'}...")

            if not access_token:
                logger.warning("No access token provided")
                raise AuthenticationError
            
            splitwise_obj = SplitwiseUtils(access_token)
            try:
                user_info = splitwise_obj.get_current_user()
                if not user_info:
                    logger.warning("Splitwise API returned no user info")
                    raise AuthenticationError
                logger.info(f"Successfully authenticated user: {user_info.getFirstName() if hasattr(user_info, 'getFirstName') else 'Unknown'}")
            except Exception as e:
                logger.error(f"Authentication failed: {str(e)}")
                raise AuthenticationError

            request.user = user_info
            request.splitwise_obj = splitwise_obj
            request.access_token = access_token
            args[0].request = request

            return f(*args, **kwargs)

        return wrapped_f

    return wrap
