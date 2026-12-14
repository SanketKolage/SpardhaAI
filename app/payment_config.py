"""Resolve Razorpay TEST credentials without ever accepting a live key.

Temporary compatibility for an owner who stored sandbox credentials in the
live-named slots. Canonical test variables remain preferred. Never mix a
canonical API key/secret pair with the live-named slots.
"""
import os
import re


def is_test_key(key):
    return bool(re.fullmatch(r"rzp_test_[A-Za-z0-9]+", key))


def test_credentials():
    key = os.getenv("RAZORPAY_KEY_ID", "")
    secret = os.getenv("RAZORPAY_KEY_SECRET", "")
    webhook = os.getenv("RAZORPAY_WEBHOOK_SECRET", "")
    if key or secret:
        return key, secret, webhook
    # Never use these aliases when live mode or its purchase switch is enabled.
    if (os.getenv("SPARDHAAI_PAYMENT_MODE", "test").strip().lower() == "live"
            or os.getenv("ENABLE_LIVE_CHECKOUT", "").strip().lower() == "true"):
        return "", "", webhook
    alias_key = os.getenv("RAZORPAY_LIVE_KEY_ID", "")
    alias_secret = os.getenv("RAZORPAY_LIVE_KEY_SECRET", "")
    if is_test_key(alias_key) and alias_secret:
        return alias_key, alias_secret, webhook or os.getenv("RAZORPAY_LIVE_WEBHOOK_SECRET", "")
    return "", "", webhook


def test_checkout_configured(require_webhook=False):
    key, secret, webhook = test_credentials()
    return bool(is_test_key(key) and secret and (webhook or not require_webhook))
