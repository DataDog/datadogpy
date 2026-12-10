# Unless explicitly stated otherwise all files in this repository are licensed under the BSD-3-Clause License.
# This product includes software developed at Datadog (https://www.datadoghq.com/).
# Copyright 2015-Present Datadog, Inc
from typing import Any

from datadog.api.aws_integration import _warn_v1_deprecated
from datadog.api.resources import DeletableAPISubResource, ListableAPISubResource, AddableAPISubResource


class AwsLogsIntegration(DeletableAPISubResource, ListableAPISubResource, AddableAPISubResource):
    """
    A wrapper around AWS Logs API.
    """

    _resource_name = "integration"
    _resource_id = "aws"
    _sub_resource_name = ""  # type: str

    @classmethod
    def list_log_services(cls, **params):
        # type: (**Any) -> Any
        """
        List all namespace rules available as options.

        >>> api.AwsLogsIntegration.list_log_services()
        """
        _warn_v1_deprecated("AwsLogsIntegration.list_log_services", "AWSLogsIntegrationApi.list_aws_logs_services")
        cls._sub_resource_name = "logs/services"
        return super(AwsLogsIntegration, cls).get_items(id=cls._resource_id, **params)

    @classmethod
    def add_log_lambda_arn(cls, **params):
        # type: (**Any) -> Any
        """
        Attach the Lambda ARN of the Lambda created for the Datadog-AWS \
        log collection to your AWS account ID to enable log collection.

        >>> account_id = "<AWS_ACCOUNT_ID>"
        >>> lambda_arn = "<AWS_LAMBDA_ARN>"

        >>> api.AwsLogsIntegration.add_log_lambda_arn(account_id=account_id, lambda_arn=lambda_arn)
        """
        _warn_v1_deprecated(
            "AwsLogsIntegration.add_log_lambda_arn",
            "AWSIntegrationApi.update_aws_account (logs_config.lambda_forwarder.lambdas)",
        )
        cls._sub_resource_name = "logs"
        return super(AwsLogsIntegration, cls).add_items(id=cls._resource_id, **params)

    @classmethod
    def save_services(cls, **params):
        # type: (**Any) -> Any
        """
        Enable Automatic Log collection for your AWS services.

        >>> account_id = "<AWS_ACCOUNT_ID>"
        >>> services = ["s3", "elb", "elbv2", "cloudfront", "redshift", "lambda"]

        >>> api.AwsLogsIntegration.save_services()
        """
        _warn_v1_deprecated(
            "AwsLogsIntegration.save_services",
            "AWSIntegrationApi.update_aws_account (logs_config.lambda_forwarder.sources)",
        )
        cls._sub_resource_name = "logs/services"
        return super(AwsLogsIntegration, cls).add_items(id=cls._resource_id, **params)

    @classmethod
    def delete_config(cls, **params):
        # type: (**Any) -> Any
        """
        Delete a Datadog-AWS log collection configuration by removing the specific Lambda ARN \
        associated with a given AWS account.

        >>> account_id = "<AWS_ACCOUNT_ID>"
        >>> lambda_arn = "<AWS_LAMBDA_ARN>"

        >>> api.AwsLogsIntegration.delete_config(account_id=account_id, lambda_arn=lambda_arn)
        """
        _warn_v1_deprecated(
            "AwsLogsIntegration.delete_config",
            "AWSIntegrationApi.update_aws_account (logs_config.lambda_forwarder.lambdas)",
        )
        cls._sub_resource_name = "logs"
        return super(AwsLogsIntegration, cls).delete_items(id=cls._resource_id, **params)

    @classmethod
    def check_lambda(cls, **params):
        # type: (**Any) -> Any
        """
        Check function to see if a lambda_arn exists within an account. \
        This sends a job on our side if it does not exist, then immediately returns \
        the status of that job. Subsequent requests will always repeat the above, so this endpoint \
        can be polled intermittently instead of blocking.

        Returns a status of 'created' when it's checking if the Lambda exists in the account.
        Returns a status of 'waiting' while checking.
        Returns a status of 'checked and ok' if the Lambda exists.
        Returns a status of 'error' if the Lambda does not exist.

        >>> account_id = "<AWS_ACCOUNT_ID>"
        >>> lambda_arn = "<AWS_LAMBDA_ARN>"

        >>> api.AwsLogsIntegration.check_lambda(account_id=account_id, lambda_arn=lambda_arn)
        """
        _warn_v1_deprecated("AwsLogsIntegration.check_lambda", "the Datadog UI (this check has no v2 API equivalent)")
        cls._sub_resource_name = "logs/check_async"
        return super(AwsLogsIntegration, cls).add_items(id=cls._resource_id, **params)

    @classmethod
    def check_services(cls, **params):
        # type: (**Any) -> Any
        """
        Test if permissions are present to add log-forwarding triggers for the \
        given services + AWS account. Input is the same as for save_services.
        Done async, so can be repeatedly polled in a non-blocking fashion until \
        the async request completes

        >>> account_id = "<AWS_ACCOUNT_ID>"
        >>> services = ["s3", "elb", "elbv2", "cloudfront", "redshift", "lambda"]

        >>> api.AwsLogsIntegration.check_services()
        """
        _warn_v1_deprecated("AwsLogsIntegration.check_services", "the Datadog UI (this check has no v2 API equivalent)")
        cls._sub_resource_name = "logs/services_async"
        return super(AwsLogsIntegration, cls).add_items(id=cls._resource_id, **params)

    @classmethod
    def list(cls, **params):
        # type: (**Any) -> Any
        """
        List all Datadog-AWS Logs integrations available in your Datadog organization.

        >>> api.AwsLogsIntegration.list()
        """
        _warn_v1_deprecated("AwsLogsIntegration.list", "AWSIntegrationApi.list_aws_accounts (logs_config)")
        cls._sub_resource_name = "logs"
        return super(AwsLogsIntegration, cls).get_items(id=cls._resource_id, **params)
