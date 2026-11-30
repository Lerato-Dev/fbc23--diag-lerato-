"""Business rules for account registration and sign-in."""
from app.errors import AuthenticationError, EmailAlreadyRegisteredError, InvalidCredentialsError
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services.interfaces import (
    PasswordHasher,
    TokenService,
    UserRecord,
    UserRepositoryProtocol,
)


class AuthService:
    # Connect the service to the user repository, password hasher,
    # and token service.
    def __init__(
        self,
        users: UserRepositoryProtocol,
        hasher: PasswordHasher,
        tokens: TokenService,
    ) -> None:
        # Constructor injection: the service is handed its collaborators.
        # Store the services so they can be used by other methods.
        self.users = users
        self.hasher = hasher
        self.tokens = tokens

    def register(self, data: RegisterRequest) -> UserRecord:
         # Check if the email is already registered.
        if self.users.get_by_email(data.email) is not None:
            raise EmailAlreadyRegisteredError()
         # Hash the password before saving it.
         # The original password is never stored in the database.
        password_hash = self.hasher.hash(data.password)
         # Create the user account and return the user's details.
        return self.users.create(email=data.email, password_hash=password_hash)

    def login(self, data: LoginRequest) -> str:
         # Find the account using the email provided.
        user = self.users.get_by_email(data.email)

        # If the email does not exist, hash the password anyway.
        # This helps keep the response time similar to a wrong password.
        # It also makes it harder to guess which emails are registered.
        if user is None:
            # Hash anyway so an unknown email takes about as long as a wrong
            # password; otherwise response time would reveal which emails exist.
            self.hasher.hash(data.password)
            raise InvalidCredentialsError()

         # Check whether the password matches the saved password hash.
        if not self.hasher.verify(user.password_hash, data.password):
            raise InvalidCredentialsError()
        # If the login details are correct, create a signed access token.
        # The token contains the user's ID and is used to access protected routes
        return self.tokens.create_access_token(user.id)

    def get_user_from_token(self, token: str) -> UserRecord:
        # Decode the token and get the user's ID.
        # An invalid or expired token raises an authentication error.
        user_id = self.tokens.decode_access_token(token)  # raises AuthenticationError
            # Find the user account linked to the token.
        user = self.users.get_by_id(user_id)
        # The token may still be valid even if the account was deleted.
        # Reject the token if the user no longer exists.
        if user is None:
            # Token is genuine but the account no longer exists.
            raise AuthenticationError("Invalid or expired token.")
        
        # Return the user so the protected route knows who is signed in.
        return user
