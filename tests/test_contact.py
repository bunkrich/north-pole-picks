"""About page + contact form + Discord forwarder (Dec 10, 2026, New Site Playbook #forms)."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from npp import info_pages, site
from npp.movie_page import report_link

ROOT = Path(__file__).resolve().parents[1]


class ContactForm(unittest.TestCase):
    def test_about_has_a_netlify_form_with_honeypot_and_privacy_link(self):
        html = info_pages.about_page()
        self.assertIn('data-netlify="true"', html)
        self.assertIn('netlify-honeypot="company"', html)
        self.assertIn('name="form-name" value="contact"', html)
        self.assertIn('action="/about/thanks/"', html)
        self.assertIn('href="/privacy/"', html)
        self.assertIn('id="contact"', html)
        self.assertIn("Brent Unkrich", html)          # creator credit lives on About (playbook)
        for v, _ in info_pages.CONTACT_TOPICS:
            self.assertIn(f'value="{v}"', html)

    def test_email_is_optional_and_message_required(self):
        html = info_pages.contact_form()
        email = html[html.index('id="cf-email"'):].split(">", 1)[0]
        msg = html[html.index('id="cf-message"'):].split(">", 1)[0]
        self.assertNotIn("required", email)
        self.assertIn("required", msg)

    def test_privacy_says_where_messages_go(self):
        html = info_pages.privacy_page()
        self.assertIn("Netlify", html)
        self.assertIn("Discord", html)

    def test_thanks_page_is_hidden_from_search(self):
        self.assertIn('name="robots" content="noindex"', info_pages.thanks_page())

    def test_footer_links_about_contact_privacy(self):
        html = site.page("t", "d", "/", "<main></main>")
        for href in ('href="/about/"', 'href="/about/#contact"', 'href="/privacy/"', 'href="/how-we-score/"'):
            self.assertIn(href, html)

    def test_report_link_prefills_movie_and_topic(self):
        link = report_link({"title": "Elf", "year": 2003, "id": "elf-2003"}, "where-to-watch")
        self.assertTrue(link.startswith("/about/?topic=where-to-watch&amp;movie=Elf+%282003%29"))
        self.assertTrue(link.endswith("#contact"))


@unittest.skipUnless(shutil.which("node"), "node not installed")
class DiscordForwarder(unittest.TestCase):
    def run_node(self, code):
        out = subprocess.run(["node", "--input-type=module", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    def test_message_uses_site_bot_and_blocks_pings(self):
        msg = self.run_node(
            "import {buildMessage} from './netlify/functions/submission-created.mjs';"
            "console.log(JSON.stringify(buildMessage({form_name:'contact',data:{topic:'missing',"
            "message:'@everyone add Jingle All the Way 2',email:''}})))")
        self.assertEqual(msg["username"], "North Pole Picks")
        self.assertEqual(msg["allowed_mentions"], {"parse": []})
        self.assertEqual(msg["embeds"][0]["title"], "🎬 Missing movie")
        self.assertEqual([f["name"] for f in msg["embeds"][0]["fields"]], [])   # empty fields left out

    def test_no_webhook_is_skipped_not_an_error(self):
        res = self.run_node(
            "delete process.env.DISCORD_FORMS_WEBHOOK;"
            "const {handler} = await import('./netlify/functions/submission-created.mjs');"
            "console.log(JSON.stringify(await handler({body: JSON.stringify({payload:{form_name:'contact',data:{}}})})))")
        self.assertEqual(res["statusCode"], 200)
        self.assertIn("skipped", res["body"])


if __name__ == "__main__":
    unittest.main()
