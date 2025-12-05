from aws_cdk import (
    Stack,
    App,
    Duration,
    RemovalPolicy,
    aws_s3 as s3,
    aws_dynamodb as dynamodb,
    aws_lambda as _lambda,
    aws_iam as iam,
    aws_apigatewayv2 as apigw,
    aws_apigatewayv2_integrations as integrations,
    CfnOutput
)
from constructs import Construct
import os

class GenAICareerCopilotStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # 1. Create S3 Bucket
        bucket = s3.Bucket(self, "GenAIContentBucket",
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
            cors=[s3.CorsRule(
                allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.PUT, s3.HttpMethods.POST, s3.HttpMethods.HEAD],
                allowed_origins=["*"],
                allowed_headers=["*"]
            )]
        )

        # 2. Create DynamoDB Tables
        users_table = dynamodb.Table(self, "UsersTable",
            partition_key=dynamodb.Attribute(name="user_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY
        )

        reports_table = dynamodb.Table(self, "VerificationReportsTable",
            partition_key=dynamodb.Attribute(name="report_id", type=dynamodb.AttributeType.STRING),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY
        )

        # 3. Create IAM Role
        # Note: AdministratorAccess is used for hackathon speed/simplicity as requested.
        # In production, use least privilege.
        lambda_role = iam.Role(self, "GenAILambdaRole",
            assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"),
            managed_policies=[
                iam.ManagedPolicy.from_aws_managed_policy_name("AdministratorAccess")
            ]
        )

        # 4. Create Lambda Layer
        dependency_layer = _lambda.LayerVersion(self, "DependencyLayer",
            code=_lambda.Code.from_asset("layers/reportlab"),
            compatible_runtimes=[_lambda.Runtime.PYTHON_3_11],
            description="Layer containing reportlab and other dependencies"
        )

        # 5. Create Lambda Functions
        # Common environment variables
        env_vars = {
            "BUCKET_NAME": bucket.bucket_name,
            "USERS_TABLE": users_table.table_name,
            "REPORTS_TABLE": reports_table.table_name
        }
        
        lambda_code = _lambda.Code.from_asset("backend")

        face_login_fn = _lambda.Function(self, "FaceLoginFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.auth.handler",
            code=lambda_code,
            role=lambda_role,
            timeout=Duration.seconds(60),
            environment=env_vars
        )

        gen_questions_fn = _lambda.Function(self, "GenQuestionsFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.interview.handler",
            code=lambda_code,
            role=lambda_role,
            timeout=Duration.seconds(60),
            environment=env_vars
        )

        gen_resume_fn = _lambda.Function(self, "GenResumeFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.resume.handler",
            code=lambda_code,
            role=lambda_role,
            timeout=Duration.seconds(60),
            environment=env_vars,
            layers=[dependency_layer]
        )

        speak_fn = _lambda.Function(self, "SpeakFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.speak.handler",
            code=lambda_code,
            role=lambda_role,
            timeout=Duration.seconds(60),
            environment=env_vars
        )

        presign_fn = _lambda.Function(self, "PresignFn",
            runtime=_lambda.Runtime.PYTHON_3_11,
            handler="handlers.presign.handler",
            code=lambda_code,
            role=lambda_role,
            timeout=Duration.seconds(60),
            environment=env_vars
        )

        # 6. Create HTTP API Gateway
        http_api = apigw.HttpApi(self, "GenAICareerCopilotApi",
            cors_preflight=apigw.CorsPreflightOptions(
                allow_origins=["*"],
                allow_methods=[apigw.CorsHttpMethod.ANY],
                allow_headers=["*"]
            )
        )

        # Add Routes
        http_api.add_routes(
            path="/login",
            methods=[apigw.HttpMethod.POST],
            integration=integrations.HttpLambdaIntegration("FaceLoginIntegration", face_login_fn)
        )

        http_api.add_routes(
            path="/interview",
            methods=[apigw.HttpMethod.POST],
            integration=integrations.HttpLambdaIntegration("GenQuestionsIntegration", gen_questions_fn)
        )

        http_api.add_routes(
            path="/resume",
            methods=[apigw.HttpMethod.POST],
            integration=integrations.HttpLambdaIntegration("GenResumeIntegration", gen_resume_fn)
        )

        http_api.add_routes(
            path="/speak",
            methods=[apigw.HttpMethod.POST],
            integration=integrations.HttpLambdaIntegration("SpeakIntegration", speak_fn)
        )

        http_api.add_routes(
            path="/presign",
            methods=[apigw.HttpMethod.GET],
            integration=integrations.HttpLambdaIntegration("PresignIntegration", presign_fn)
        )

        # OUTPUT: The API Gateway Invoke URL
        CfnOutput(self, "ApiUrl", value=http_api.url)

app = App()
GenAICareerCopilotStack(app, "GenAICareerCopilotStack")
app.synth()
