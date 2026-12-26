##  Tomato Live – Real-Time Food Delivery Backend



A backend system for food delivery operations built with FastAPI, PostgreSQL, Redis, and Celery. It supports authentication, order management, rider dispatch, live tracking, payment verification, and AI-powered customer support.



## Features



- Authentication: JWT-based authentication and role-based access.

- Order Management: Order creation, lifecycle management, and idempotency.

- Rider Management: Rider availability and real-time location updates.

- Automated Dispatch: Nearby rider discovery and time-limited delivery offers.

- Live Tracking: Server-Sent Events (SSE) and ETA estimation.

- Payment Webhooks: HMAC-SHA256 signature verification and idempotent payment processing.

- AI Customer Support: Gemini-powered responses grounded in verified order information.



##Tech Stack



- Python 3.9

- FastAPI

- PostgreSQL

- SQLAlchemy

- Redis

- Celery

- JWT Authentication

- Google Gemini API

- Docker and Docker Compose



##Project Structure



text

tomato-live/

├── app/

│   ├── models/

│   ├── routers/

│   ├── schemas/

│   ├── services/

│   ├── workers/

│   ├── main.py

│   ├── config.py

│   ├── database.py

│   ├── redis_client.py

│   ├── security.py

│   └── celery_app.py

├── scripts/

├── tests/

├── docker-compose.yml

├── requirements.txt

├── .env.example

└── README.md





##Setup and Installation



### 1. Clone the repository




git clone <YOUR_GITHUB_REPOSITORY_URL>

cd tomato-live





### 2. Create and activate virtual environment




python -m venv venv





Windows PowerShell:





.venvScriptsActivate.ps1





### 3. Install dependencies




pip install -r requirements.txt





### 4. Configure environment variables



Create a `.env` file using `.env.example` as a reference.



Configure your database URL, Redis URL, JWT secret, webhook secret, and Gemini API key. Do not commit `.env` or expose credentials.



### 5. Start services




docker compose up -d





### 6. Run the FastAPI application




uvicorn app.main:app --reload





### 7. Start the Celery worker



Open another terminal, activate the virtual environment, and run:




python -m celery -A app.celery_app.celery_app worker --pool=solo --loglevel=info





##API Documentation



Once the application is running, visit:



- Swagger UI: `http://127.0.0.1:8000/docs`

- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`



##Testing



## Testing

Automated API tests are included using Pytest and FastAPI TestClient.

Run the test suite:

```bash
pytest -v
```

Current test coverage:
- Root endpoint response
- OpenAPI documentation availability
- Order and support API route registration

**Latest result:** 3 test cases passed.




pytest -v





The project also includes scripts for creating test riders, restaurants, and delivery offers.



##Security Notes



- Keep API keys and secrets in environment variables.

- Use a strong, unique JWT secret.

- Verify payment webhook signatures before processing events.

- Never commit `.env` files or access tokens.



##Project Status



The core authentication, order, rider dispatch, tracking, payment webhook, and AI support workflows have been functionally exercised during development. Run the automated test suite and review the results before deployment.



##Author

Anuj Kushwaha

