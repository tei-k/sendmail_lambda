#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
AWS Lambda function for sending customer inquiry emails via SendGrid.
"""

import os
import sys
import logging
from typing import Dict, Any, Optional, Tuple

# Add vendor directory to Python path
sys.path.append(os.path.join(os.path.abspath(os.path.dirname(__file__)), 'vendor'))

import sendgrid
from sendgrid.helpers.mail import Email, Content, Mail

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Constants
SENDGRID_API_KEY = os.environ.get('SENDGRID_API_KEY', '_SENDGRID_API_KEY_')
TO_EMAIL = os.environ.get('TO_EMAIL', '_TO_EMAIL_')
FROM_EMAIL = os.environ.get('FROM_EMAIL', '_FROM_EMAIL_')
SUBJECT_TEMPLATE = "{kind}({id} : {name})"

# Email body template
EMAIL_BODY_TEMPLATE = """
ID : {id}
ゲーム内の名前 : {name}
メールアドレス : {email}
アプリのバージョン : {appver}
ご利用機種 : {machine}
OS,及びバージョン : {os}
問題発生した日時 : {date}
問い合わせの種類 : {kind}
評価 : {evaluation}
お問い合わせ内容 :
============================
{message}
============================
"""

# Required fields for validation
REQUIRED_FIELDS = ['id', 'name', 'email']


def extract_inquiry_data(event: Dict[str, Any]) -> Dict[str, str]:
    """
    Extract and normalize inquiry data from the Lambda event.

    Args:
        event: The Lambda event containing inquiry data

    Returns:
        Dictionary containing normalized inquiry data
    """
    return {
        'id': event.get('id', ''),
        'name': event.get('name', ''),
        'email': event.get('email', ''),
        'date': event.get('happenDate', ''),
        'kind': event.get('kind', ''),
        'machine': event.get('machine', ''),
        'os': event.get('os', ''),
        'appver': event.get('appver', ''),
        'evaluation': event.get('other-evaluation', ''),
        'message': event.get('message', '')
    }


def validate_inquiry_data(data: Dict[str, str]) -> Tuple[bool, Optional[str]]:
    """
    Validate that required fields are present in the inquiry data.

    Args:
        data: Dictionary containing inquiry data

    Returns:
        Tuple of (is_valid, error_message)
    """
    missing_fields = [field for field in REQUIRED_FIELDS if not data.get(field)]

    if missing_fields:
        error_msg = f"Missing required fields: {', '.join(missing_fields)}"
        logger.warning(error_msg)
        return False, error_msg

    return True, None


def create_email_body(data: Dict[str, str]) -> str:
    """
    Create the email body from inquiry data.

    Args:
        data: Dictionary containing inquiry data

    Returns:
        Formatted email body string
    """
    return EMAIL_BODY_TEMPLATE.format(**data)


def create_email_subject(data: Dict[str, str]) -> str:
    """
    Create the email subject from inquiry data.

    Args:
        data: Dictionary containing inquiry data

    Returns:
        Formatted email subject string
    """
    return SUBJECT_TEMPLATE.format(
        kind=data['kind'],
        id=data['id'],
        name=data['name']
    )


def send_email(subject: str, body: str) -> int:
    """
    Send email using SendGrid API.

    Args:
        subject: Email subject
        body: Email body content

    Returns:
        HTTP status code from SendGrid API

    Raises:
        Exception: If SendGrid API call fails
    """
    try:
        sg = sendgrid.SendGridAPIClient(apikey=SENDGRID_API_KEY)

        mail_from = Email(FROM_EMAIL)
        mail_to = Email(TO_EMAIL)
        content = Content("text/plain", body)
        mail = Mail(mail_from, subject, mail_to, content)

        response = sg.client.mail.send.post(request_body=mail.get())

        logger.info(f"Email sent successfully. Status code: {response.status_code}")
        return response.status_code

    except Exception as e:
        logger.error(f"Failed to send email: {str(e)}")
        raise


def determine_response_message(status_code: int) -> str:
    """
    Determine the response message based on HTTP status code.

    Args:
        status_code: HTTP status code from SendGrid API

    Returns:
        Response message string
    """
    if 200 <= status_code < 300:
        return 'success'
    elif 400 <= status_code < 500:
        return 'bad request'
    else:
        return 'server error'


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, str]:
    """
    AWS Lambda handler function for processing customer inquiry emails.

    Args:
        event: Lambda event containing inquiry data
        context: Lambda context object

    Returns:
        Dictionary containing the result status
    """
    try:
        # Extract inquiry data from event
        inquiry_data = extract_inquiry_data(event)

        # Validate required fields
        is_valid, error_message = validate_inquiry_data(inquiry_data)
        if not is_valid:
            return {'result': 'bad request', 'error': error_message}

        # Create email content
        email_body = create_email_body(inquiry_data)
        email_subject = create_email_subject(inquiry_data)

        # Send email
        status_code = send_email(email_subject, email_body)

        # Determine response
        result_message = determine_response_message(status_code)

        return {'result': result_message}

    except Exception as e:
        logger.error(f"Unexpected error in lambda_handler: {str(e)}")
        return {'result': 'server error', 'error': str(e)}
