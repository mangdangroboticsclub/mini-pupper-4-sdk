import unittest

from mpx_tool.storefront import normalise_banner_url, normalise_icon_url, normalise_manifest_metadata, normalise_tags


class StorefrontMetadataTests(unittest.TestCase):
    def test_tags_are_trimmed_and_case_insensitively_deduplicated(self):
        self.assertEqual(normalise_tags([" Dance ", "dance", "Moves", ""]), ["Dance", "Moves"])
        self.assertEqual(normalise_tags(None), [])

    def test_tags_must_be_a_bounded_string_array(self):
        for value in ("dance", [1], ["x" * 41], [str(i) for i in range(17)]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalise_tags(value)

    def test_manifest_normalisation_preserves_omission_semantics(self):
        unchanged = normalise_manifest_metadata({"title": "Legacy"})
        self.assertNotIn("tags", unchanged)
        self.assertNotIn("icon_url", unchanged)
        self.assertNotIn("banner_url", unchanged)
        cleared = normalise_manifest_metadata({"tags": [], "icon_url": "", "banner_url": ""})
        self.assertEqual(cleared, {"tags": [], "icon_url": "", "banner_url": ""})
        normalised = normalise_manifest_metadata({"tags": [" Dance ", "dance"]})
        self.assertEqual(normalised["tags"], ["Dance"])
        self.assertNotIn("icon_url", normalised)
        self.assertNotIn("banner_url", normalised)

    def test_icon_requires_an_absolute_https_webp_url(self):
        url = "https://cdn.example.com/icons/dance.webp"
        self.assertEqual(normalise_icon_url(url), url)
        qualified = "https://cdn.example.com/icons/dance.WEBP?version=2#icon"
        self.assertEqual(normalise_icon_url(qualified), qualified)
        self.assertIsNone(normalise_icon_url(""))
        self.assertIsNone(normalise_icon_url(None))
        for value in (
            "http://example.com/icon.png",
            "/icon.png",
            "https://user:pass@example.com/i.png",
            "https://:443/icon.png",
            "https://example.com:bad/icon.png",
            "https://example.com:99999/icon.png",
            "https://exa mple.com/icon.png",
            "https://example.com\\evil/icon.webp",
            "https://cdn.example.com/icons/dance.png",
            "https://cdn.example.com/icons/dance.jpg",
            "https://cdn.example.com/icons/dance",
            "https://cdn.example.com/icons/dance.webp.exe",
            42,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalise_icon_url(value)

    def test_banner_uses_the_same_https_url_rules(self):
        url = "https://images.example.com/banners/dance.webp"
        self.assertEqual(normalise_banner_url(f"  {url}  "), url)
        self.assertIsNone(normalise_banner_url(""))
        for value in (
            "http://example.com/banner.webp",
            "https://user@example.com/banner.webp",
            "https://:443/banner.webp",
            "https://example.com:bad/banner.webp",
            "https://exa mple.com/banner.webp",
            "https://images.example.com/banners/dance.png",
            "https://images.example.com/banners/dance",
            42,
        ):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "banner_url"):
                normalise_banner_url(value)

    def test_manifest_normalises_banner_without_requiring_icon(self):
        url = "https://images.example.com/banners/dance.webp"
        result = normalise_manifest_metadata({"banner_url": url})
        self.assertEqual(result["banner_url"], url)
        self.assertNotIn("icon_url", result)


if __name__ == "__main__":
    unittest.main()
