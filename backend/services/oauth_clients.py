"""Google OAuth/OpenID Connect client."""
from authlib.integrations.flask_client import OAuth

oauth = OAuth()


def init_oauth(app) -> None:
    oauth.init_app(app)
    if app.config.get("SECRET_KEY"):
        google_id = app.config["GOOGLE_CLIENT_ID"]
        google_secret = app.config["GOOGLE_CLIENT_SECRET"]
        if google_id and google_secret:
            oauth.register(
                name="google",
                client_id=google_id,
                client_secret=google_secret,
                server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
                client_kwargs={"scope": "openid email profile", "code_challenge_method": "S256"},
            )

def get_google_client():
    """None when Google credentials or Flask's OAuth state key are missing."""
    return oauth.create_client("google")
