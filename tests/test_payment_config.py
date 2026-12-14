"""Sandbox credential resolution tests; no database or network required."""
import os
import unittest
from unittest.mock import patch
from app import payment_config as cfg


class TestPaymentConfiguration(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)

    def aliases(self, key='rzp_test_SandboxKey'):
        os.environ.update(RAZORPAY_LIVE_KEY_ID=key,
                          RAZORPAY_LIVE_KEY_SECRET='sandbox-secret',
                          RAZORPAY_LIVE_WEBHOOK_SECRET='sandbox-webhook')

    def test_missing(self):
        self.assertFalse(cfg.test_checkout_configured())

    def test_test_aliases_and_webhook(self):
        self.aliases()
        self.assertEqual(cfg.test_credentials(), ('rzp_test_SandboxKey', 'sandbox-secret', 'sandbox-webhook'))
        self.assertTrue(cfg.test_checkout_configured(require_webhook=True))

    def test_canonical_credentials_win(self):
        self.aliases()
        os.environ.update(RAZORPAY_KEY_ID='rzp_test_Canonical', RAZORPAY_KEY_SECRET='canonical-secret', RAZORPAY_WEBHOOK_SECRET='canonical-webhook')
        self.assertEqual(cfg.test_credentials(), ('rzp_test_Canonical', 'canonical-secret', 'canonical-webhook'))

    def test_no_mixed_api_pair(self):
        self.aliases()
        os.environ['RAZORPAY_KEY_ID'] = 'rzp_test_Canonical'
        self.assertFalse(cfg.test_checkout_configured())
        del os.environ['RAZORPAY_KEY_ID']
        os.environ['RAZORPAY_KEY_SECRET'] = 'canonical-secret'
        self.assertFalse(cfg.test_checkout_configured())

    def test_live_keys_fail_closed(self):
        self.aliases('rzp_live_RealKey')
        self.assertFalse(cfg.test_checkout_configured())
        os.environ.update(RAZORPAY_KEY_ID='rzp_live_RealKey', RAZORPAY_KEY_SECRET='live-secret')
        self.assertFalse(cfg.test_checkout_configured())

    def test_aliases_never_used_in_live_mode_or_with_checkout_switch(self):
        self.aliases()
        os.environ['SPARDHAAI_PAYMENT_MODE'] = 'live'
        self.assertFalse(cfg.test_checkout_configured())
        os.environ['SPARDHAAI_PAYMENT_MODE'] = 'test'
        os.environ['ENABLE_LIVE_CHECKOUT'] = 'TRUE'
        self.assertFalse(cfg.test_checkout_configured())

    def test_webhook_resolution_and_missing_webhook(self):
        self.aliases()
        os.environ['RAZORPAY_WEBHOOK_SECRET'] = 'canonical-webhook'
        self.assertEqual(cfg.test_credentials()[2], 'canonical-webhook')
        del os.environ['RAZORPAY_WEBHOOK_SECRET']
        del os.environ['RAZORPAY_LIVE_WEBHOOK_SECRET']
        self.assertTrue(cfg.test_checkout_configured())
        self.assertFalse(cfg.test_checkout_configured(require_webhook=True))

    def test_invalid_test_key(self):
        for key in ('rzp_test_', 'rzp_test_bad key','rzp_live_RealKey'):
            with self.subTest(key=key):
                self.aliases(key)
                self.assertFalse(cfg.test_checkout_configured())


if __name__ == '__main__':
    unittest.main()
