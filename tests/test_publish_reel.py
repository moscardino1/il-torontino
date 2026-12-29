import unittest
from unittest.mock import patch

from tools.publish_reel import public_url


class PublicMediaUrlTest(unittest.TestCase):
    def test_uses_the_served_file_name(self):
        with patch.dict('os.environ', {
            'MEDIA_PUBLIC_BASE': 'https://moscardino1.github.io/il-torontino',
            'MEDIA_NAME': 'reel-28d2b18177d5.mp4',
        }):
            self.assertEqual(
                public_url(),
                'https://moscardino1.github.io/il-torontino/reel-28d2b18177d5.mp4',
            )

    def test_refuses_missing_file_name(self):
        with patch.dict('os.environ', {'MEDIA_PUBLIC_BASE': 'https://example.com'}, clear=True):
            with self.assertRaises(SystemExit):
                public_url()


if __name__ == '__main__':
    unittest.main()
