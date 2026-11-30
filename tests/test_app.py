import io
import tempfile
import unittest
from pathlib import Path

from werkzeug.security import generate_password_hash

import app as application


class StorefrontTests(unittest.TestCase):
    def setUp(self):
        self.database = tempfile.mktemp(suffix=".db")
        application.app.config.update(TESTING=True, DATABASE=self.database, SECRET_KEY="test-secret")
        self.client = application.app.test_client()
        self.client.get("/shop")  # Initializes schema and the session token.

    def tearDown(self):
        Path(self.database).unlink(missing_ok=True)

    def csrf(self):
        with self.client.session_transaction() as session_data:
            return session_data["csrf_token"]

    def test_first_owner_can_be_created_from_the_setup_screen(self):
        setup = self.client.post(
            "/owner/setup",
            data={
                "csrf_token": self.csrf(), "email": "first@example.com",
                "password": "a-very-secure-password", "confirm_password": "a-very-secure-password",
            },
        )
        self.assertEqual(setup.status_code, 302)
        self.assertEqual(self.client.get("/owner").status_code, 200)

    def test_checkout_and_owner_order_management(self):
        self.client.post("/cart/add/1", data={"csrf_token": self.csrf(), "quantity": 2})
        checkout = self.client.post(
            "/checkout",
            data={
                "csrf_token": self.csrf(), "customer_name": "Ava", "email": "ava@example.com",
                "phone": "123456789", "address": "1 Rue Cacao", "city": "Paris", "postal_code": "75001",
            },
        )
        self.assertEqual(checkout.status_code, 302)
        self.assertIn("/order/", checkout.location)
        self.assertEqual(self.client.get("/owner").status_code, 302)

        with application.app.app_context():
            application.get_db().execute(
                "INSERT INTO admins (email, password_hash, created_at) VALUES (?, ?, ?)",
                ("owner@example.com", generate_password_hash("very-secure-password"), application.now()),
            )
            application.get_db().commit()

        signed_in = self.client.post(
            "/owner/login",
            data={"csrf_token": self.csrf(), "email": "owner@example.com", "password": "very-secure-password"},
        )
        self.assertEqual(signed_in.status_code, 302)
        self.assertEqual(self.client.get("/owner").status_code, 200)
        self.assertEqual(self.client.get("/owner/orders").status_code, 200)
        status_update = self.client.post(
            "/owner/orders/1/status", data={"csrf_token": self.csrf(), "status": "preparing"}
        )
        self.assertEqual(status_update.status_code, 302)
        product_create = self.client.post(
            "/owner/products/new",
            data={
                "csrf_token": self.csrf(), "name": "Apricot Praline", "origin": "Paris, France",
                "cacao_percent": 58, "price": "24.00", "stock": 12,
                "description": "A bright seasonal praline.", "image_url": "https://example.com/apricot.jpg",
            },
        )
        self.assertEqual(product_create.status_code, 302)
        self.assertIn(b"Apricot Praline", self.client.get("/owner/products").data)

    def test_choco_craft_branding_and_smooth_page_assets(self):
        # 1. Home page renders Choco Craft branding and smooth transitions scripts
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        home_html = home.data.decode("utf-8")
        self.assertIn("Choco Craft", home_html)
        self.assertIn("CHOCO CRAFT", home_html)
        self.assertIn("/static/transitions.js", home_html)
        self.assertIn("/static/home.js", home_html)

        # 2. Collections page renders unified branding
        shop = self.client.get("/shop")
        self.assertEqual(shop.status_code, 200)
        shop_html = shop.data.decode("utf-8")
        self.assertIn("Choco Craft", shop_html)
        self.assertIn("The Tasting Collections", shop_html)

        # 3. Product page renders
        product = self.client.get("/product/grand-cru-nacional")
        self.assertEqual(product.status_code, 200)
        product_html = product.data.decode("utf-8")
        self.assertIn("65% Grand Cru Nacional", product_html)
        self.assertIn("Choco Craft", product_html)

        # 4. Health check reflects new company name
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["service"], "choco-craft")

        # 5. Order references use CC- prefix
        self.client.post("/cart/add/1", data={"csrf_token": self.csrf(), "quantity": 1})
        checkout = self.client.post(
            "/checkout",
            data={
                "csrf_token": self.csrf(), "customer_name": "Oliver", "email": "oliver@example.com",
                "phone": "987654321", "address": "12 Boulevard Saint-Germain", "city": "Paris", "postal_code": "75005",
            },
        )
        self.assertEqual(checkout.status_code, 302)
        order_ref = checkout.location.split("/order/")[-1]
        self.assertTrue(order_ref.startswith("CC-"), f"Order reference {order_ref} should start with CC-")

    def test_rupees_currency_formatting_and_showcase_prices(self):
        self.assertEqual(application.format_inr(320000), "₹3,200.00")
        self.assertEqual(application.format_inr(12500000), "₹1,25,000.00")
        shop_html = self.client.get("/shop").data.decode("utf-8")
        self.assertIn("₹3,200.00", shop_html)
        self.assertIn("INR ₹", shop_html)
        home_html = self.client.get("/").data.decode("utf-8")
        self.assertIn("₹3,200", home_html)
        self.assertIn("INR ₹", home_html)

    def test_customer_auth_wishlist_cart_and_checkout_integration(self):
        # 1. Guest adds item to wishlist & cart
        wl = self.client.post(
            "/wishlist/toggle/1",
            data={"csrf_token": self.csrf()},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(wl.status_code, 200)
        self.assertTrue(wl.get_json()["saved"])

        add_ajax = self.client.post(
            "/cart/add/1",
            data={"csrf_token": self.csrf(), "quantity": 1},
            headers={"X-Requested-With": "XMLHttpRequest"},
        )
        self.assertEqual(add_ajax.status_code, 200)
        self.assertEqual(add_ajax.get_json()["count"], 1)

        # 2. Register new customer account (wishlist + cart preserved)
        reg = self.client.post(
            "/register",
            data={
                "csrf_token": self.csrf(),
                "full_name": "Zoya Khan",
                "email": "zoya@example.com",
                "phone": "+91 9876543210",
                "password": "password123",
                "confirm_password": "password123",
            },
        )
        self.assertEqual(reg.status_code, 302)
        account_page = self.client.get("/account")
        self.assertEqual(account_page.status_code, 200)
        self.assertIn("Zoya Khan", account_page.data.decode("utf-8"))
        self.assertIn("65% Grand Cru Nacional", account_page.data.decode("utf-8"))  # synced wishlist

        # 3. Checkout as logged-in customer links order to user account
        co = self.client.post(
            "/checkout",
            data={
                "csrf_token": self.csrf(),
                "customer_name": "Zoya Khan",
                "email": "zoya@example.com",
                "phone": "+91 9876543210",
                "address": "42 Marine Drive",
                "city": "Mumbai",
                "postal_code": "400001",
            },
        )
        self.assertEqual(co.status_code, 302)
        order_ref = co.location.split("/order/")[-1]
        self.assertIn(order_ref, self.client.get("/account").data.decode("utf-8"))

        # 4. Logout & Login back in
        self.client.post("/logout", data={"csrf_token": self.csrf()})
        self.assertEqual(self.client.get("/account").status_code, 302)
        login = self.client.post(
            "/login",
            data={"csrf_token": self.csrf(), "email": "zoya@example.com", "password": "password123"},
        )
        self.assertEqual(login.status_code, 302)
        self.assertEqual(self.client.get("/account").status_code, 200)

        # 5. Cart remove works cleanly
        self.client.post("/cart/add/2", data={"csrf_token": self.csrf(), "quantity": 1})
        rem = self.client.post("/cart/remove/2", data={"csrf_token": self.csrf()})
        self.assertEqual(rem.status_code, 302)
        self.assertEqual(self.client.get("/api/cart").get_json()["count"], 0)

    def test_admin_login_with_requested_credentials(self):
        setup = self.client.post(
            "/owner/setup",
            data={
                "csrf_token": self.csrf(),
                "email": "aslam@gmail.com",
                "password": "aslam@2005",
                "confirm_password": "aslam@2005",
            },
        )
        self.assertEqual(setup.status_code, 302)
        self.client.post("/owner/logout", data={"csrf_token": self.csrf()})
        self.assertEqual(self.client.get("/owner").status_code, 302)

        login = self.client.post(
            "/owner/login",
            data={"csrf_token": self.csrf(), "email": "aslam@gmail.com", "password": "aslam@2005"},
        )
        self.assertEqual(login.status_code, 302)
        dash = self.client.get("/owner")
        self.assertEqual(dash.status_code, 200)
        self.assertIn("Maison Executive Overview", dash.data.decode("utf-8"))

    def test_owner_can_add_upload_edit_toggle_and_delete_products(self):
        # Sign in as owner
        self.client.post(
            "/owner/setup",
            data={
                "csrf_token": self.csrf(),
                "email": "aslam@gmail.com",
                "password": "aslam@2005",
                "confirm_password": "aslam@2005",
            },
        )

        # 1. Invalid form input flashes errors and returns 400 with preserved values
        bad = self.client.post(
            "/owner/products/new",
            data={
                "csrf_token": self.csrf(),
                "name": "Idukki Cardamom Bar",
                "origin": "Kerala, India",
                "cacao_percent": "150",
                "price": "1850",
                "stock": "10",
                "description": "Fragrant green cardamom dark bar.",
            },
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn("Idukki Cardamom Bar", bad.data.decode("utf-8"))
        self.assertIn("between 1 and 100", bad.data.decode("utf-8"))

        # 2. Valid product creation with blank URL uses default image
        ok = self.client.post(
            "/owner/products/new",
            data={
                "csrf_token": self.csrf(),
                "name": "Idukki Cardamom Bar",
                "origin": "Kerala, India",
                "cacao_percent": "70",
                "price": "1850",
                "stock": "10",
                "image_url": "",
                "description": "Fragrant green cardamom dark bar.",
            },
        )
        self.assertEqual(ok.status_code, 302)
        self.assertIn("Idukki Cardamom Bar", self.client.get("/shop").data.decode("utf-8"))
        self.assertIn("₹1,850.00", self.client.get("/shop").data.decode("utf-8"))

        # Check API includes the new product with description
        api_items = self.client.get("/api/products").get_json()
        created = next((p for p in api_items if p["name"] == "Idukki Cardamom Bar"), None)
        self.assertIsNotNone(created)
        self.assertEqual(created["price_formatted"], "₹1,850.00")
        self.assertEqual(created["description"], "Fragrant green cardamom dark bar.")

        # 3. Upload local image file on edit
        old_upload_dir = application.UPLOAD_FOLDER
        with tempfile.TemporaryDirectory() as tmpdir:
            application.UPLOAD_FOLDER = Path(tmpdir)
            try:
                edit_res = self.client.post(
                    f"/owner/products/{created['id']}/edit",
                    data={
                        "csrf_token": self.csrf(),
                        "name": "Idukki Cardamom Reserve",
                        "origin": "Kerala, India",
                        "cacao_percent": "72",
                        "price": "2100",
                        "stock": "14",
                        "image_file": (io.BytesIO(b"fake-png-bytes"), "cardamom.png"),
                        "description": "Refined cardamom ganache bar.",
                    },
                    content_type="multipart/form-data",
                )
                self.assertEqual(edit_res.status_code, 302)
                updated_items = self.client.get("/api/products").get_json()
                updated = next(p for p in updated_items if p["id"] == created["id"])
                self.assertEqual(updated["name"], "Idukki Cardamom Reserve")
                self.assertTrue(updated["image_url"].startswith("/static/uploads/"))
                self.assertTrue(updated["image_url"].endswith("_cardamom.png"))
            finally:
                application.UPLOAD_FOLDER = old_upload_dir

        # 4. Toggle visibility hides from shop, delete removes cleanly
        self.client.post(f"/owner/products/{created['id']}/toggle", data={"csrf_token": self.csrf()})
        self.assertNotIn("Idukki Cardamom Reserve", self.client.get("/shop").data.decode("utf-8"))

        del_res = self.client.post(f"/owner/products/{created['id']}/delete", data={"csrf_token": self.csrf()})
        self.assertEqual(del_res.status_code, 302)
        self.assertNotIn("Idukki Cardamom Reserve", self.client.get("/owner/products").data.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
