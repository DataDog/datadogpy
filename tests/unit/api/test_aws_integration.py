# Unless explicitly stated otherwise all files in this repository are licensed under the BSD-3-Clause License.
# This product includes software developed at Datadog (https://www.datadoghq.com/).
# Copyright 2015-Present Datadog, Inc
import warnings

from datadog import api
from tests.unit.api.helper import DatadogAPIWithInitialization

V1_CALLS = [
    (lambda: api.AwsIntegration.list(), "AwsIntegration.list", "list_aws_accounts"),
    (lambda: api.AwsIntegration.create(account_id="1", role_name="r"), "AwsIntegration.create", "create_aws_account"),
    (lambda: api.AwsIntegration.update(account_id="1", role_name="r"), "AwsIntegration.update", "update_aws_account"),
    (lambda: api.AwsIntegration.delete(account_id="1", role_name="r"), "AwsIntegration.delete", "delete_aws_account"),
    (lambda: api.AwsIntegration.list_namespace_rules(), "list_namespace_rules", "list_aws_namespaces"),
    (lambda: api.AwsIntegration.generate_new_external_id(), "generate_new_external_id", "create_new_aws_external_id"),
    (lambda: api.AwsLogsIntegration.list(), "AwsLogsIntegration.list", "list_aws_accounts"),
    (lambda: api.AwsLogsIntegration.list_log_services(), "list_log_services", "list_aws_logs_services"),
    (lambda: api.AwsLogsIntegration.add_log_lambda_arn(account_id="1", lambda_arn="a"), "add_log_lambda_arn", "lambda"),
    (lambda: api.AwsLogsIntegration.delete_config(account_id="1", lambda_arn="a"), "delete_config", "lambdas"),
    (lambda: api.AwsLogsIntegration.save_services(account_id="1", services=["s3"]), "save_services", "sources"),
    (lambda: api.AwsLogsIntegration.check_lambda(account_id="1", lambda_arn="a"), "check_lambda", "no v2 API"),
    (lambda: api.AwsLogsIntegration.check_services(account_id="1", services=["s3"]), "check_services", "no v2 API"),
]


class TestAwsIntegrationV1Deprecation(DatadogAPIWithInitialization):
    def test_v1_methods_warn_and_still_call_v1(self):
        for call, old, new in V1_CALLS:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                call()
            deprecations = [w for w in caught if issubclass(w.category, DeprecationWarning)]
            assert len(deprecations) == 1, old
            message = str(deprecations[0].message)
            assert old in message and new in message, message
            assert "datadog-api-client" in message, message
            # The warning points at the caller, not at datadogpy internals.
            assert deprecations[0].filename == __file__, deprecations[0].filename
            (_, url), _ = self.request_mock.call_args()
            assert "/api/v1/integration/aws" in url, url
