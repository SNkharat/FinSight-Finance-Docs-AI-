# Week 2: REST APIs, JWT and Roles

> Week 2 learning notes. Read top to bottom and try the examples.
> Time needed: about 3 to 4 hours of reading and practice, before we build.
>
> **Done when:** a **Postman collection** with **environments** and **tests** covers login, token refresh and every endpoint, and a **Viewer gets 403** when trying to write.

---

## Part A: What is an API?

### 1. The idea

Right now FinSight's data can only be seen in the **Django admin**, a website made for humans. In Week 3 we build a **React dashboard**, and later a mobile app or another service might want the data too.

They can't click around the admin. They need a way to **ask for data and get it back as plain data**, not a web page. That's an **API** (Application Programming Interface).

```
React dashboard  ──"give me invoices"──►  Django API  ──SQL──►  PostgreSQL
                 ◄──── JSON data ───────
```

**Restaurant analogy:**
- **You** (React) don't go into the kitchen (database).
- You tell the **waiter** (API) what you want from the **menu** (the list of endpoints).
- The waiter brings back your food (JSON data).

### 2. JSON: the language of APIs

JSON is text that looks like Python dictionaries and lists:

```json
{
  "id": 42,
  "invoice_number": "INV-00042",
  "vendor": 7,
  "invoice_date": "2026-11-03",
  "total": "11800.00",
  "status": "paid",
  "lines": [
    {"line_number": 1, "description": "Printer paper", "quantity": "4.000", "amount": "1000.00"}
  ]
}
```

Notice that `"total": "11800.00"` is a **string**, not a number. DRF sends Decimals as strings on purpose, so no precision is lost (the money rule again!).

### 3. REST: a standard way to design APIs

**REST** is a set of conventions, so every API looks familiar. The main ideas:

**a) Everything is a "resource" with a URL (a noun, plural):**

| URL | Means |
|-----|-------|
| `/api/invoices/` | the **collection** of all invoices |
| `/api/invoices/42/` | **one** invoice, with id 42 |

**b) The HTTP method says what to do (the verb):**

| Method | Action | Example | CRUD |
|--------|--------|---------|------|
| `GET` | Read | `GET /api/invoices/` → list; `GET /api/invoices/42/` → one | **R**ead |
| `POST` | Create | `POST /api/invoices/` with JSON body | **C**reate |
| `PUT` | Replace all fields | `PUT /api/invoices/42/` | **U**pdate |
| `PATCH` | Change some fields | `PATCH /api/invoices/42/` `{"status": "paid"}` | **U**pdate |
| `DELETE` | Delete | `DELETE /api/invoices/42/` | **D**elete |

> ❌ Not REST: `/api/getInvoices`, `/api/deleteInvoice?id=42`
> ✅ REST: `GET /api/invoices/`, `DELETE /api/invoices/42/`

**c) Status codes say what happened:**

| Code | Name | Meaning | FinSight example |
|------|------|---------|------------------|
| **200** | OK | Success | List of invoices returned |
| **201** | Created | New thing created | Invoice created with POST |
| **204** | No Content | Success, nothing to return | Invoice deleted |
| **400** | Bad Request | Your data is wrong | Total is negative, date missing |
| **401** | Unauthorized | **Who are you?** Not logged in, or token expired | No token sent |
| **403** | Forbidden | **I know who you are, but you're not allowed** | Viewer tries to create an invoice |
| **404** | Not Found | Doesn't exist (or you can't see it) | `/api/invoices/99999/` |
| **500** | Server Error | Bug in our code | (we try to never see this) |

> **401 vs 403 is a favourite interview question.**
> 401 = "show me your ID card". 403 = "I saw your ID card, and you can't come in."

**d) Stateless:** every request carries everything needed (including who you are). The server doesn't "remember" you between requests. That's why we need **tokens** (Part E).

---

## Part B: Django REST Framework (DRF)

### 4. Why DRF?

You *could* build an API with plain Django, but DRF gives you, ready-made:

| DRF gives | Without DRF you'd write |
|-----------|-------------------------|
| **Serializers**: model ↔ JSON, with validation | Manual dict building and checking |
| **ViewSets + Routers**: full CRUD in a few lines | One view per URL per method |
| **Authentication + Permissions** | Your own login and access checks |
| **Pagination, filtering, search** | Manual `LIMIT/OFFSET` and query parsing |
| **Browsable API**: try the API in a browser | Nothing |

### 5. The 3 building blocks

```
Request ──► URL (router) ──► ViewSet ──► Serializer ──► Model ──► Database
                               │             │
                       "what to do"    "how to convert
                       + who may do it  and validate data"
```

| Block | Job | Analogy |
|-------|-----|---------|
| **Serializer** | Converts model objects ↔ JSON, and **validates** incoming data | A **translator** |
| **ViewSet** | Handles the request: list, retrieve, create, update, delete | The **waiter** |
| **Router** | Creates the URLs automatically | The **menu** |

---

### 6. Serializers

```python
from rest_framework import serializers
from .models import Vendor

class VendorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vendor
        fields = ["id", "name", "tax_id", "email", "category", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]
```

**Two directions:**

```
Vendor object  ──serialize──►    {"id": 7, "name": "Acme", ...}     (GET: model → JSON)
{"name": "Acme", ...}  ──deserialize + validate──►  Vendor object   (POST: JSON → model)
```

`ModelSerializer` reads your model and builds the fields automatically. It even knows `max_length=200`, `unique` constraints, and `choices`.

| Option | Meaning |
|--------|---------|
| `fields = [...]` | Which fields appear in the JSON. **Always list them.** Never use `"__all__"`, or you might leak a field you add later. |
| `read_only_fields` | Shown in responses, but **ignored** if the client sends them (nobody should set their own `id`) |

#### Validation

Field-level, one field:
```python
def validate_total(self, value):
    if value < 0:
        raise serializers.ValidationError("Total cannot be negative.")
    return value
```

Object-level, comparing several fields:
```python
def validate(self, data):
    if data.get("due_date") and data["due_date"] < data["invoice_date"]:
        raise serializers.ValidationError("Due date cannot be before invoice date.")
    return data
```

If validation fails, DRF automatically answers **400** with a helpful message:
```json
{"due_date": ["Due date cannot be before invoice date."]}
```

#### Nested serializers: invoice + its lines

```python
class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["id", "line_number", "description", "quantity", "unit_price", "amount"]

class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineSerializer(many=True, read_only=True)   # uses related_name="lines"
    vendor_name = serializers.CharField(source="vendor.name", read_only=True)

    class Meta:
        model = Invoice
        fields = ["id", "invoice_number", "vendor", "vendor_name", "invoice_date", "total", "status", "lines"]
```

- `many=True`: a **list** of lines
- `source="vendor.name"`: follow the relationship to get the vendor's name, so React doesn't need a second request

---

### 7. Views: from long to short

DRF has several levels. We'll use **ViewSets**, the shortest. It helps to see what they replace:

**Level 1: APIView** (you write everything)
```python
class VendorList(APIView):
    def get(self, request):
        vendors = Vendor.objects.all()
        return Response(VendorSerializer(vendors, many=True).data)

    def post(self, request):
        serializer = VendorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=201)
# ...and another class for GET/PUT/PATCH/DELETE on /vendors/<id>/
```

**Level 2: ModelViewSet** (DRF writes it all)
```python
from rest_framework import viewsets

class VendorViewSet(viewsets.ModelViewSet):
    queryset = Vendor.objects.all()
    serializer_class = VendorSerializer
```

These **3 lines** give you list, create, retrieve, update, partial update and delete. 🎉

| ViewSet type | Gives you |
|--------------|-----------|
| `ModelViewSet` | All 6 actions (full CRUD) |
| `ReadOnlyModelViewSet` | Only `list` and `retrieve` (GET) |

### 8. Routers: automatic URLs

```python
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register("vendors", VendorViewSet)
router.register("invoices", InvoiceViewSet)

urlpatterns = [path("api/", include(router.urls))]
```

The router creates:

| URL | Methods | ViewSet action |
|-----|---------|----------------|
| `/api/vendors/` | GET | `list` |
| `/api/vendors/` | POST | `create` |
| `/api/vendors/7/` | GET | `retrieve` |
| `/api/vendors/7/` | PUT / PATCH | `update` / `partial_update` |
| `/api/vendors/7/` | DELETE | `destroy` |

### 9. Customising a ViewSet

```python
class InvoiceViewSet(viewsets.ModelViewSet):
    serializer_class = InvoiceSerializer

    def get_queryset(self):
        # Only this user's company, and avoid N+1 queries
        return (Invoice.objects
                .filter(company=self.request.user.company)
                .select_related("vendor")
                .prefetch_related("lines"))

    def perform_create(self, serializer):
        # The client doesn't choose the company: we set it from the logged-in user
        serializer.save(company=self.request.user.company)
```

| Method | Use it to |
|--------|-----------|
| `get_queryset()` | Decide **which rows** this request may see |
| `perform_create()` | Add values the client must **not** control (company, created_by) |
| `@action(detail=False)` | Add an extra endpoint, e.g. `/api/reports/top-vendors/` |

---

## Part C: Pagination, filtering, search, ordering

### 10. Pagination: don't send 1,000 invoices at once

```python
# settings.py
REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
}
```

Response:
```json
{
  "count": 1019,
  "next": "http://localhost:8000/api/invoices/?page=2",
  "previous": null,
  "results": [ ...25 invoices... ]
}
```

`GET /api/invoices/?page=3` → invoices 51 to 75. React uses `count` to show "Page 3 of 41".

### 11. Filtering, search and ordering

With the **django-filter** package:

```python
class InvoiceViewSet(viewsets.ModelViewSet):
    filterset_fields = ["status", "vendor", "currency"]
    search_fields = ["invoice_number", "vendor__name"]
    ordering_fields = ["invoice_date", "total"]
```

| URL | Meaning |
|-----|---------|
| `/api/invoices/?status=unpaid` | **filter**: exact match |
| `/api/invoices/?vendor=7&status=paid` | several filters (AND) |
| `/api/invoices/?search=acme` | **search**: contains text, in any of the search fields |
| `/api/invoices/?ordering=-total` | **sort**: biggest total first |
| `/api/invoices/?status=unpaid&ordering=invoice_date&page=2` | all combined |

Week 3's React tables use exactly these URLs for their filter boxes.

---

## Part D: Custom user model (and why we reset the database)

### 12. The problem

FinSight users need **two extra things** that Django's built-in `User` doesn't have:
- a **role**: Admin, Accountant or Viewer
- a **company**: which company's data they belong to

### 13. Two options

| Option | How | Verdict |
|--------|-----|---------|
| **Profile model** | A separate `Profile` table, `OneToOneField(User)`, with role and company | Works, but every check needs `user.profile.role`, plus an extra JOIN |
| **Custom user model** | Our own `User(AbstractUser)` with role and company **on the user itself** | ✅ **Django's official recommendation** |

Django's docs say: *"If you're starting a new project, it's highly recommended to set up a custom user model."* The catch: it must be set up **before the first migration**, because other tables (admin log, permissions) point to the user table. We already migrated in Week 1.

**Our solution:** our data is **fake** and can be recreated with one command (`seed_data`). So we:
1. create an `accounts` app with a custom `User`
2. set `AUTH_USER_MODEL = "accounts.User"` in settings
3. **wipe the database** with `docker compose down -v` and migrate again from scratch
4. re-seed and re-create the superuser

> 💡 Real-life lesson: in a production project with real data, changing the user model later is a **big, risky job**. This is why you create a custom user model on **day 1** of every new Django project, even if it's empty at first.

```python
# accounts/models.py
from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        ACCOUNTANT = "accountant", "Accountant"
        VIEWER = "viewer", "Viewer"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VIEWER)
    company = models.ForeignKey("finance.Company", on_delete=models.PROTECT, null=True, blank=True, related_name="users")
```

- `AbstractUser`: **inherit everything** from Django's normal user (username, password hashing, email, is_superuser...) and **add** our fields.
- `default=Role.VIEWER`: new users get the **least** power by default. This is the **principle of least privilege**.

---

## Part E: Authentication with JWT

### 14. Authentication vs Authorization

| Word | Question | Week 2 tool |
|------|----------|-------------|
| **Authentication** | **Who are you?** | JWT tokens (SimpleJWT) |
| **Authorization** | **What are you allowed to do?** | Permissions + roles |

### 15. Why tokens and not sessions?

The admin uses **sessions**: after login, the browser stores a **cookie**, and the server keeps a record of it in the `django_session` table.

For an API used by React (and maybe mobile apps or other services), **tokens** are more common:

```
1. POST /api/auth/token/  {"username": "asha", "password": "..."}
                           ──►  checks password
                           ◄──  {"access": "eyJhbGci...", "refresh": "eyJhbGci..."}

2. GET /api/invoices/
   Header:  Authorization: Bearer eyJhbGci...      ← the access token
                           ──►  checks the token's signature, no DB lookup needed
                           ◄──  200 + invoices
```

Like a **cinema ticket**: you show your ID once at the counter (login) and get a ticket (token). Then you only show the ticket at each door (request).

### 16. What's inside a JWT?

A **JWT** (JSON Web Token, said "jot") has **3 parts** separated by dots:

```
eyJhbGciOiJIUzI1NiJ9 . eyJ1c2VyX2lkIjo3LCJleHAiOjE3...} . SflKxwRJSMeKKF2QT4fwpM...
       HEADER                    PAYLOAD                         SIGNATURE
```

| Part | Contains | Example |
|------|----------|---------|
| **Header** | The algorithm used | `{"alg": "HS256", "typ": "JWT"}` |
| **Payload** | "Claims": data about the user | `{"user_id": 7, "exp": 1767..., "role": "viewer"}` |
| **Signature** | A seal made with Django's `SECRET_KEY` | (random-looking text) |

**Important:**
- The header and payload are only **encoded** (base64), **not encrypted**. Anyone can read them: paste a token into https://jwt.io and see. **Never put secrets in a JWT.**
- The **signature** is what makes it safe. If someone changes `"role": "viewer"` to `"role": "admin"`, the signature no longer matches and Django **rejects** the token. Only someone with the `SECRET_KEY` can make a valid signature. (This is why `SECRET_KEY` lives in `.env`!)

### 17. Access token and refresh token

| Token | Lifetime | Used for |
|-------|----------|----------|
| **Access** | Short (e.g. **15 minutes**) | Sent with **every** API request |
| **Refresh** | Long (e.g. **1 day**) | Used **only** to get a new access token |

**Why two tokens?** A token can't be "cancelled" easily, because the server doesn't store it. If an **access** token is stolen, it stops working within 15 minutes. The **refresh** token is sent much less often, so it's less exposed.

```
00:00  Login              → access (valid until 00:15) + refresh (valid until tomorrow)
00:05  GET /invoices/     → uses access ✅
00:16  GET /invoices/     → access expired → 401 ❌
00:16  POST /api/auth/token/refresh/  {"refresh": "..."}  → new access ✅
00:16  GET /invoices/     → uses the new access ✅
```

In Week 3, React does the refresh **automatically** when it gets a 401.

### 18. SimpleJWT setup (preview)

```python
# settings.py
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",   # login required everywhere by default
    ],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
}

# urls.py
path("api/auth/token/", TokenObtainPairView.as_view()),     # login
path("api/auth/token/refresh/", TokenRefreshView.as_view()), # refresh
```

> **Secure by default:** `IsAuthenticated` as the default means every new endpoint **requires login automatically**. You never "forget" to protect one.

---

## Part F: Permissions and roles

### 19. FinSight's 3 roles

| Action | Admin | Accountant | Viewer |
|--------|:-----:|:----------:|:------:|
| **Read** everything in their company (GET) | ✅ | ✅ | ✅ |
| **Create / edit** vendors, documents, invoices, bank transactions (POST, PUT, PATCH) | ✅ | ✅ | ❌ **403** |
| **Delete** anything (DELETE) | ✅ | ❌ **403** | ❌ **403** |
| Manage **companies** | ✅ | ❌ **403** | ❌ **403** |

Why can't Accountants delete? In finance, deleting records destroys the **audit trail**. A mistaken invoice should be marked `cancelled`, not deleted. Only an Admin can truly delete.

### 20. A custom permission class

```python
from rest_framework.permissions import SAFE_METHODS, BasePermission

class RolePermission(BasePermission):
    """Viewer: read only. Accountant: read + write, no delete. Admin: everything."""

    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:       # GET, HEAD, OPTIONS
            return True
        if request.method == "DELETE":
            return user.role == "admin"
        return user.role in ("admin", "accountant")   # POST, PUT, PATCH
```

- `SAFE_METHODS` = methods that only **read**: `GET`, `HEAD`, `OPTIONS`
- Return `True` = allowed. Return `False` = DRF answers **403** (or **401** if not logged in).

### 21. Multi-tenancy: each company sees only its own data

**Permissions** answer "may you do this **action**?". But a Viewer from Company A must also never **see** Company B's invoices. That's done in `get_queryset()`:

```python
def get_queryset(self):
    return Invoice.objects.filter(company=self.request.user.company)
```

If a Company A user asks for `GET /api/invoices/<id of a Company B invoice>/`, the row isn't in their queryset, so they get **404**, not 403. Returning 404 doesn't even reveal that the invoice **exists**. This is safer.

> This is **the most common security bug** in real APIs: forgetting to filter by owner/company. It's even #1 on the **OWASP API Security Top 10**, called "Broken Object Level Authorization". We'll put the filter in **one shared base class**, so no ViewSet can forget it.

---

## Part G: API documentation with drf-spectacular

### 22. OpenAPI

**OpenAPI** (formerly "Swagger") is a standard file format that **describes** an API: every URL, method, field and response. **drf-spectacular** generates it **automatically** from your ViewSets and serializers.

| URL | What you get |
|-----|--------------|
| `/api/schema/` | The OpenAPI file (YAML), which tools can read |
| `/api/docs/` | **Swagger UI**: an interactive page where you can try every endpoint in the browser |

Bonus: **Postman can import** `/api/schema/` and create a request for every endpoint automatically.

---

## Part H: Postman

### 23. What is Postman?

An app for **sending API requests by hand and testing the responses**, without writing any frontend. The roadmap rule: *test every endpoint in Postman before writing the React screen for it.*

### 24. The key ideas

| Concept | Meaning | FinSight example |
|---------|---------|------------------|
| **Request** | One API call: method + URL + headers + body | `POST {{base_url}}/api/invoices/` |
| **Collection** | A folder of saved requests | "FinSight API" with sub-folders Auth, Vendors, Invoices... |
| **Environment** | A set of **variables** you can switch between | "Local" → `base_url = http://localhost:8000`; later "AWS" → `https://finsight...` |
| **Variable** | `{{name}}`, replaced when the request is sent | `{{base_url}}`, `{{access_token}}`, `{{invoice_id}}` |
| **Tests (post-response script)** | JavaScript that **checks** the response | "status is 200", "response has `results`" |
| **Collection Runner** | Runs **all** requests in order and shows pass/fail | One click to test the whole API |

### 25. Example: login saves the token automatically

Request: `POST {{base_url}}/api/auth/token/`
Body (raw JSON):
```json
{"username": "{{admin_username}}", "password": "{{admin_password}}"}
```

**Scripts → Post-response:**
```javascript
pm.test("Login returns 200", function () {
    pm.response.to.have.status(200);
});

const data = pm.response.json();
pm.test("Response has access and refresh tokens", function () {
    pm.expect(data).to.have.property("access");
    pm.expect(data).to.have.property("refresh");
});

// Save the tokens so every other request can use them
pm.environment.set("access_token", data.access);
pm.environment.set("refresh_token", data.refresh);
```

Then on the **collection**: **Authorization → Bearer Token → `{{access_token}}`**. Every request in the collection inherits it. You never copy-paste a token again.

### 26. Example: test that a Viewer gets 403

Request: `POST {{base_url}}/api/vendors/` (logged in as the **viewer**)
```javascript
pm.test("Viewer cannot create a vendor (403)", function () {
    pm.response.to.have.status(403);
});
```

This is exactly the Week 2 **done when** check. In Week 10, **Newman** (Postman's command-line runner) will run this whole collection automatically in GitHub Actions on every push.

---

## Part I: What we will build this week

```
Step 1  Install DRF, SimpleJWT, drf-spectacular, django-filter
Step 2  accounts app + custom User (role, company) → reset DB → migrate → re-seed
Step 3  Serializers for all 7 models (+ nested invoice lines, validation)
Step 4  ViewSets + router → CRUD for every model
Step 5  Company scoping (get_queryset) + RolePermission
Step 6  JWT login, refresh, and /api/auth/me/ ("who am I?")
Step 7  Pagination, filtering, search, ordering
Step 8  Top-vendors report endpoint (reuses Week 1's queries.py!)
Step 9  OpenAPI docs at /api/docs/
Step 10 Seed 3 demo users (admin, accountant, viewer)
Step 11 Postman collection + environment + tests → Viewer gets 403 ✅
```

### The endpoints

| Endpoint | Methods |
|----------|---------|
| `/api/auth/token/` | POST (login) |
| `/api/auth/token/refresh/` | POST |
| `/api/auth/me/` | GET |
| `/api/companies/` | GET, POST, PUT, PATCH, DELETE |
| `/api/vendors/` | GET, POST, PUT, PATCH, DELETE |
| `/api/documents/` | GET, POST, PUT, PATCH, DELETE |
| `/api/invoices/` | GET, POST, PUT, PATCH, DELETE |
| `/api/invoice-lines/` | GET, POST, PUT, PATCH, DELETE |
| `/api/bank-transactions/` | GET, POST, PUT, PATCH, DELETE |
| `/api/reconciliation-matches/` | GET, POST, PUT, PATCH, DELETE |
| `/api/reports/top-vendors/` | GET |
| `/api/docs/` | Swagger UI (browser) |

---

## Practice checklist

- [ ] I can explain REST: resources, HTTP methods, status codes
- [ ] I know the difference between **401** and **403**
- [ ] I can explain what a serializer does in both directions
- [ ] I know what `ModelViewSet` + router give me for free
- [ ] I can explain the 3 parts of a JWT and why the signature matters
- [ ] I know why there are **two** tokens (access + refresh)
- [ ] I can explain why `get_queryset()` must filter by company
- [ ] I know why we used a custom user model (and why on day 1 next time)
- [ ] I can create a Postman environment, use `{{variables}}`, and write a test
- [ ] **Done when:** Postman collection covers login, refresh and every endpoint, and a Viewer gets 403 on writes

## Self-check quiz

1. Which HTTP method and URL would you use to change only the status of invoice 42?
2. What's the difference between 401 and 403?
3. Why does DRF send `"total": "11800.00"` as a string?
4. Why should `fields = "__all__"` be avoided in serializers?
5. Can anyone read what's inside a JWT? Then why can't they fake one?
6. Why is the access token short-lived?
7. A Company A user requests a Company B invoice. Why do we return 404 and not 403?
8. Why is `IsAuthenticated` set as the **default** permission?
9. What's the difference between a Postman collection and an environment?

<details>
<summary>Answers</summary>

1. `PATCH /api/invoices/42/` with body `{"status": "paid"}`.
2. 401: not authenticated (no token, or the token is invalid or expired). 403: authenticated, but not allowed to do this.
3. To avoid floating-point rounding. A string keeps the exact decimal value.
4. A field added to the model later (maybe a secret or internal one) would appear in the API automatically, without anyone noticing.
5. Yes, the header and payload are only base64-encoded. They can't fake one because the signature is made with the server's `SECRET_KEY`; any change breaks the signature.
6. Tokens can't easily be cancelled. A short lifetime limits the damage if one is stolen.
7. 404 doesn't reveal that the invoice exists. The row simply isn't in their company-filtered queryset.
8. "Secure by default": every new endpoint requires login automatically, so you can't forget to protect one.
9. A collection is a group of saved **requests**. An environment is a set of **variables** (like `base_url`) that you can switch, for example Local vs Cloud.

</details>

---

## Where to learn more (optional)

- DRF tutorial: https://www.django-rest-framework.org/tutorial/quickstart/
- SimpleJWT: https://django-rest-framework-simplejwt.readthedocs.io/
- drf-spectacular: https://drf-spectacular.readthedocs.io/
- Postman Learning Center: https://learning.postman.com/
- OWASP API Security Top 10: https://owasp.org/API-Security/

**Next step:** after reading, we start building on the `feature/week2-rest-api` branch, beginning with Step 1.
