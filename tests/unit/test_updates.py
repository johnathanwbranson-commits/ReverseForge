import io,json,unittest
from reverseforge_app.core import update_check as U
class UpdateTests(unittest.TestCase):
    def test_newer(self):
        def response(req,timeout):
            self.assertEqual(req.full_url,U.API)
            self.assertEqual(timeout,10)
            return io.BytesIO(json.dumps({"tag_name":"v0.10.0","draft":False,"prerelease":False}).encode())
        self.assertTrue(U.check("0.9.1",response)["newer"])
    def test_equal(self):
        self.assertFalse(U.check("0.9.1",lambda *a,**k:io.BytesIO(b'{"tag_name":"v0.9.1"}'))["newer"])
    def test_prerelease_rejected(self):
        with self.assertRaises(ValueError):U.check("0.9.1",lambda *a,**k:io.BytesIO(b'{"tag_name":"v0.10.0","prerelease":true}'))
    def test_invalid_tag(self):
        with self.assertRaises(ValueError):U.version("not a version")
    def test_no_untrusted_release_url(self):
        result=U.check("0.9.1",lambda *a,**k:io.BytesIO(b'{"tag_name":"v0.9.2","html_url":"https://example.org"}'))
        self.assertEqual(result["url"],U.RELEASES)
if __name__=="__main__":unittest.main()
