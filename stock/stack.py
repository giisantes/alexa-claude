"""Generate the uploadable AWS SAM template from the same code as lambda.zip."""
import json
from pathlib import Path

ROOT = Path(__file__).parent


def ref(name):
    return {"Ref": name}


def template():
    table = {"Type": "AWS::DynamoDB::Table", "Condition": "Remember",
             "Properties": {"BillingMode": "PAY_PER_REQUEST",
                            "AttributeDefinitions": [{"AttributeName": "account", "AttributeType": "S"}],
                            "KeySchema": [{"AttributeName": "account", "KeyType": "HASH"}]}}
    access = {"Type": "AWS::IAM::Policy", "Condition": "Remember", "Properties": {
        "PolicyName": "JarvisProjectMemory", "Roles": [ref("JarvisRole")],
        "PolicyDocument": {"Version": "2012-10-17", "Statement": [{
            "Effect": "Allow", "Action": ["dynamodb:GetItem","dynamodb:PutItem","dynamodb:DeleteItem"],
            "Resource": {"Fn::GetAtt": ["Projects","Arn"]}}]}}}
    function = {"Type": "AWS::Serverless::Function", "Properties": {
        "Runtime": "python3.12", "Handler": "index.lambda_handler", "Timeout": 8, "MemorySize": 256,
        "InlineCode": (ROOT / "handler.py").read_text(),
        "Environment": {"Variables": {
            "SKILL_ID": ref("SkillId"), "ANTHROPIC_API_KEY": ref("ApiKey"),
            "PROJECT_TABLE": {"Fn::If": ["Remember", ref("Projects"), ""]}}},
        "Events": {"Voice": {"Type": "AlexaSkill", "Properties": {"SkillId": ref("SkillId")}}}}}
    return {"AWSTemplateFormatVersion": "2010-09-09", "Transform": "AWS::Serverless-2016-10-31",
            "Description": "Jarvis UK private Alexa skill with optional shared project memory",
            "Parameters": {
                "SkillId": {"Type": "String","AllowedPattern": "amzn1[.]ask[.]skill[.][a-zA-Z0-9-]+"},
                "ApiKey": {"Type": "String","NoEcho": True,"MinLength": 12},
                "ProjectMemory": {"Type": "String","Default": "off","AllowedValues": ["off","on"]}},
            "Conditions": {"Remember": {"Fn::Equals": [ref("ProjectMemory"),"on"]}},
            "Resources": {"Projects": table, "MemoryAccess": access, "Jarvis": function},
            "Outputs": {"Endpoint": {"Value": {"Fn::GetAtt": ["Jarvis","Arn"]}}}}


def generate():
    (ROOT / "stack.json").write_text(json.dumps(template(), indent=2)+"\n")


if __name__ == "__main__":
    generate()
