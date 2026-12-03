
import json
from functools import lru_cache
from typing import Protocol

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, EndpointConnectionError


class SecretsSettings(Protocol):
    aws_region: str
    aws_secrets_endpoint_url: str | None
    aws_secrets_secret_name: str
    aws_access_key_id: str | None
    aws_secret_access_key: str | None


@lru_cache(maxsize=1)
def _get_secrets(
    secret_name: str,
    region: str,
    endpoint_url: str | None,
    access_key_id: str | None,
    secret_access_key: str | None,
) -> dict:
    client_options: dict[str, object] = {
        "region_name": region,
        "config": Config(connect_timeout=2, read_timeout=2, retries={"max_attempts": 1}),
    }
    if endpoint_url:
        client_options["endpoint_url"] = endpoint_url
    if access_key_id and secret_access_key:
        client_options["aws_access_key_id"] = access_key_id
        client_options["aws_secret_access_key"] = secret_access_key
    elif access_key_id or secret_access_key:
        raise ValueError(
            "Both AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY must be configured together."
        )

    client = boto3.client("secretsmanager", **client_options)
    try:
        response = client.get_secret_value(SecretId=secret_name)

        secret_string = response["SecretString"]
        secrets = None

        try:
            secrets = json.loads(secret_string)
            if isinstance(secrets, str):
                secrets = json.loads(secrets)
        except Exception:
            pass

        if not isinstance(secrets, dict):
            import re
            pairs = re.findall(
                r'["\']?([A-Za-z0-9_]+)["\']?\s*:\s*["\']?([^,\}\r\n"\']+)["\']?',
                secret_string,
            )
            if pairs:
                secrets = {key.strip(): value.strip() for key, value in pairs}

        if not isinstance(secrets, dict):
            raise ValueError(
                f"SecretString could not be parsed as a JSON object: {secret_string!r}"
            )

        required_keys = [
            "POSTGRES_USER",
            "POSTGRES_PASSWORD",
            "TOKEN_SECRET_KEY"
        ]

        for key in required_keys:
            if key not in secrets or not secrets[key]:
                raise ValueError(
                    f"Required key '{key}' is missing or empty "
                    f"in secret '{secret_name}'"
                )

        return secrets

    except ClientError as error:
        error_code = error.response["Error"]["Code"]

        if error_code == "ResourceNotFoundException":
            message = f"Secret '{secret_name}' was not found in Secrets Manager."
        elif error_code == "AccessDeniedException":
            message = (
                f"Access denied retrieving secret '{secret_name}'. "
                "Check AWS credentials and Secrets Manager/KMS permissions."
            )
        else:
            message = (
                f"Unable to retrieve secret '{secret_name}'. "
                f"AWS error: {error_code}"
            )

        raise RuntimeError(message) from error

    except EndpointConnectionError as error:
        raise RuntimeError(
            f"Cannot connect to Secrets Manager endpoint "
            f"while retrieving '{secret_name}'."
        ) from error

    except (json.JSONDecodeError, KeyError, ValueError) as error:
        raise RuntimeError(
            f"Invalid secret configuration for '{secret_name}': {error}"
        ) from error


def get_secrets(settings: SecretsSettings) -> dict:
    return _get_secrets(
        settings.aws_secrets_secret_name,
        settings.aws_region,
        settings.aws_secrets_endpoint_url,
        settings.aws_access_key_id,
        settings.aws_secret_access_key,
    )
