# Tomato Live – Real-Time Food Delivery Backend

A real-time food delivery backend system built with FastAPI, PostgreSQL, Redis, and Celery.

Tomato Live provides a backend infrastructure for managing food delivery operations, including user authentication, order processing, automated rider dispatch, live delivery tracking, secure payment verification, and AI-powered customer support.

---

## Features

### M1 – Authentication and Authorization
- JWT-based authentication.
- User registration and login.
- Role-based access control.
- Access and refresh token management.
- Secure password hashing.
- Request validation and authentication protection.

### M2 – Order Management
- Customer order creation and retrieval.
- Server-side order total calculation.
- Order lifecycle management.
- Idempotent order creation using Idempotency-Key.
- Role-based order status transitions.
- Customer order cancellation rules.

### M3 – Rider Management
- Rider availability management.
- Real-time rider location updates using Redis GEO.
- Rider online/offline status management.
- Location freshness validation.
- Rider capacity management.

### M4 – Automated Rider Dispatch
- Nearby rider discovery using geographical distance.
- Automatic delivery offer generation.
- Time-limited rider offers.
- Offer expiration and reassignment.
- Race-safe rider assignment.
- Rider capacity and availability validation.

### M5 – Live Order Tracking
- Server-Sent Events (SSE).
- Periodic order tracking updates.
- Rider location information.
- Estimated delivery time calculation.
- Tracking heartbeat events.

### M6 – Payment Webhooks
- HMAC-SHA256 signature verification.
- Webhook timestamp validation.
- Payment amount verification.
- Idempotent payment processing.
- Successful and failed payment handling.
- Secure payment event validation.

### M7 – AI Customer Support
- Google Gemini-powered customer support.
- Order-specific information retrieval.
- Delivery delay classification.
- Responses grounded in verified order information.
- Customer-specific order access protection.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.9 | Backend programming |
| FastAPI | REST API development |
| PostgreSQL | Relational database |
| SQLAlchemy | ORM and database operations |
| Redis | Geolocation and caching |
| Celery | Asynchronous background tasks |
| JWT | Authentication |
| Google Gemini API | AI-powered customer support |
| Pytest | Automated testing |
| Docker | Service management |

---

## Project Structure


tomato-live/
│
├── app/                              # Main application package
│   │
│   ├── models/                       # Database models
│   │   ├── order.py                  # Order model and lifecycle
│   │   ├── payment.py                # Payment transaction model
│   │   ├── rider.py                  # Rider profile and availability
│   │   ├── rider_offer.py            # Rider delivery offers
│   │   ├── user.py                   # User accounts and roles
│   │   └── __init__.py
│   │
│   ├── routers/                      # FastAPI API endpoints
│   │   ├── auth.py                   # Registration, login and JWT
│   │   ├── orders.py                 # Order management and tracking
│   │   ├── payments.py               # Payment webhook verification
│   │   ├── riders.py                 # Rider location and offers
│   │   ├── support.py                # AI customer support APIs
│   │   └── __init__.py
│   │
│   ├── schemas/                      # Request/response validation
│   │   ├── auth.py                   # Authentication schemas
│   │   ├── order.py                  # Order schemas
│   │   ├── rider.py                  # Rider schemas
│   │   └── __init__.py
│   │
│   ├── services/                     # Business logic
│   │   ├── dispatch.py               # Nearby rider discovery
│   │   ├── eta_service.py             # Delivery ETA calculation
│   │   ├── offer_service.py           # Rider offer management
│   │   ├── support_service.py         # AI support and delay classification
│   │   └── __init__.py
│   │
│   ├── workers/                      # Background processing
│   │   ├── dispatch_worker.py         # Asynchronous rider dispatch
│   │   └── __init__.py
│   │
│   ├── celery_app.py                 # Celery application configuration
│   ├── config.py                     # Environment configuration
│   ├── database.py                   # Database connection and sessions
│   ├── dependencies.py               # Authentication and authorization
│   ├── main.py                       # FastAPI application entry point
│   ├── redis_client.py               # Redis connection setup
│   ├── security.py                   # Password hashing and JWT utilities
│   └── __init__.py                   # Application package initializer
│
├── scripts/                          # Development and testing utilities
│   ├── create_restaurant.py          # Create restaurant test account
│   ├── create_rider.py               # Create rider test account
│   ├── create_test_offer.py          # Generate test delivery offers
│   └── test_nearby_riders.py         # Test nearby rider discovery
│
├── tests/                            # Automated test suite
│   ├── conftest.py                   # Shared test fixtures
│   ├── test_api.py                   # API health and documentation tests
│   ├── test_auth.py                  # Authentication tests
│   ├── test_dispatch.py              # Rider dispatch tests
│   ├── test_orders.py                # Order management tests
│   ├── test_payments.py               # Payment webhook tests
│   ├── test_riders.py                # Rider management tests
│   ├── test_rider_offers.py          # Rider offer tests
│   └── test_support.py               # AI customer support tests
│
├── docker-compose.yml                # Service orchestration
├── requirements.txt                  # Python dependencies
├── pytest.ini                        # Pytest configuration
├── .env.example                      # Environment variable template
├── .gitignore                        # Git ignored files
└── README.md                         # Project documentation


---

## Installation and Setup

### Prerequisites

Install the following before running the project:

- Python 3.9 or higher
- PostgreSQL
- Redis
- Docker and Docker Compose (if using the provided Compose configuration)
- Google Gemini API key

### 1. Clone the repository


git clone https://github.com/anuj-kush/tomato-live.git
cd tomato-live



### 2. Create a virtual environment


python -m venv venv


Windows PowerShell:

powershell
.\venv\Scripts\Activate.ps1


### 3. Install dependencies


python -m pip install --upgrade pip
pip install -r requirements.txt


### 4. Configure Environment Variables

Create your local environment file from the provided template.

Windows PowerShell:

powershell
Copy-Item .env.example .env


Linux / macOS:


cp .env.example .env


Open .env and configure the required values:

env
APP_NAME=Tomato Live
DEBUG=True

DATABASE_URL=postgresql+psycopg://tomato_user:tomato_password@localhost:5433/tomato_live
REDIS_URL=redis://localhost:6379/0

JWT_SECRET=replace_with_a_secure_random_secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

WEBHOOK_SECRET=replace_with_your_webhook_secret
GEMINI_API_KEY=your_gemini_api_key


Use the actual variable names and configuration format defined in .env.example.

Security notes:
- Never commit your .env file.
- Never publish API keys, passwords, JWT secrets, or webhook secrets.
- Keep .env.example limited to placeholder values.



### 5. Start Required Services (PostgreSQL and Redis)

Tomato Live uses Docker Compose to run PostgreSQL and Redis.

The project includes the following services:

| Service | Docker Image | Port |
|---|---|---|
| PostgreSQL | postgres:16 | 5433 |
| Redis | redis:7-alpine | 6379 |

Start the services:


docker compose up -d


Check running containers:


docker compose ps


Both PostgreSQL and Redis should be running.

Check PostgreSQL health:


docker exec tomato_postgres pg_isready -U tomato_user -d tomato_live


Expected response:

tomato_live - accepting connections


Check Redis connection:


docker exec tomato_redis redis-cli ping


Expected response:

PONG


Database configuration:

Configure the following values in your .env file:

env
DATABASE_URL=postgresql+psycopg://tomato_user:tomato_password@localhost:5433/tomato_live
REDIS_URL=redis://localhost:6379/0


Use your actual database credentials if you change the Docker Compose defaults.

Stop the services:


docker compose down


To stop the containers without deleting persistent database data, use the command above. Avoid docker compose down -v unless you intentionally want to delete the volumes.

### 6. Run the FastAPI application


uvicorn app.main:app --reload


The application will be available at:


http://127.0.0.1:8000


### 7. Start the Celery worker

Open another terminal, activate the virtual environment, and run:


python -m celery -A app.celery_app.celery_app worker --pool=solo --loglevel=info


---

## API Documentation

FastAPI automatically generates interactive API documentation.

After starting the application, access:

| Documentation | URL |
|---|---|
| Swagger UI | http://127.0.0.1:8000/docs |
| OpenAPI JSON | http://127.0.0.1:8000/openapi.json |

Use Swagger UI to explore available endpoints, provide authentication tokens, and test API requests.

---

## Test Account

You can create a test customer account using the registration endpoint.

Endpoint: POST /api/auth/register

Example request:

{
  "full_name": "Test Customer",
  "email": "customer@example.com",
  "password": "Test@123456"
}


After registration, use POST /api/auth/login with the same credentials to obtain access and refresh tokens.

Note: This is an example account. Register it in your own local or deployed environment before use. Do not publish real user credentials or authentication tokens.

## Testing

The project includes automated tests using Pytest and FastAPI TestClient.

Run the complete test suite:


pytest -v


### Latest Automated Test Results

68 passed, 0 failed

The automated tests cover:

- API health and documentation.
- User registration and login.
- JWT authentication and role-based authorization.
- Order creation, retrieval, and lifecycle.
- Rider location and availability.
- Automated dispatch and rider offers.
- Payment webhook signature verification.
- Payment idempotency and validation.
- AI customer support.
- Order delay classification.

Three non-blocking warnings were reported during the latest test execution.

---

## Feature Implementation Status

| Module | Feature | Status |
|---|---|---|
| M1 | Authentication and Authorization | Implemented |
| M2 | Order Management | Implemented |
| M3 | Rider Management | Implemented |
| M4 | Automated Rider Dispatch | Implemented |
| M5 | Live Order Tracking (SSE) | Implemented |
| M6 | Payment Webhooks | Implemented |
| M7 | AI Customer Support | Implemented |

Automated test results: 68 passed, 0 failed, with 3 non-blocking warnings.

Note: Live integration and deployment verification may require additional testing.

## Security

The application includes several security mechanisms:

- Secure password hashing.
- JWT-based authentication.
- Role-based endpoint authorization.
- Server-side order total calculation.
- Idempotent order creation.
- HMAC-SHA256 payment webhook verification.
- Webhook timestamp validation.
- Payment amount validation.
- Customer-specific order access restrictions.
- Environment-based secret management.

---

## Project Status

The core M1–M7 business workflows have been implemented and manually exercised during development.

The latest automated test execution completed successfully with:

- 68 automated tests passed
- 0 test failures
- 3 non-blocking warnings

The project is ready for further integration testing and deployment preparation.

---

## 🚀 Live Deployment

Tomato Live – Food Ordering & Delivery Backend

- Live API: https://tomato-live-ezfc.onrender.com
- Swagger API Documentation: https://tomato-live-ezfc.onrender.com/docs
- GitHub Repository: https://github.com/anuj-kush/tomato-live

The backend is deployed on Render and provides REST APIs for user authentication, restaurant management, order processing, background task execution, and real-time order tracking.

> Note: The API is hosted on Render's free tier, so the first request may take some time if the service is inactive.

## AI Usage Log

AI tools were used as development assistants during the project.

| Area | AI Assistance |
|---|---|
| Development support | Help with understanding implementation approaches and debugging |
| Code troubleshooting | Assistance in investigating errors and resolving development issues |
| Documentation | Support in organizing README and architecture documentation |
| Testing | Assistance in understanding test failures and improving test coverage |

All project implementation decisions, code understanding, testing, and final verification were reviewed by the developer.

The developer is responsible for understanding and maintaining the submitted code.

## Author

Anuj Kushwaha

GitHub: https://github.com/anuj-kush

