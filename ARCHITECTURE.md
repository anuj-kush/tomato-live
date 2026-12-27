# Tomato Live – System Architecture

## 1. Project Overview

Tomato Live is a food ordering and delivery backend built using Python and FastAPI. It supports customer authentication, restaurant-based order creation, asynchronous order dispatch, rider location updates, and real-time order tracking.

## 2. Technology Stack

- Backend: Python, FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Authentication: JWT (Access and Refresh Tokens)
- Background Processing: Celery
- Message Broker / Cache: Redis
- Real-time Updates: Server-Sent Events (SSE)
- Deployment: Render and EthioDeploy
- API Documentation: Swagger / OpenAPI

## 3. System Architecture

flowchart TD
    A[Customer / Client] --> B[FastAPI Backend]
    B --> C[Authentication and Authorization]
    B --> D[Order Management]
    B --> E[Restaurant Management]
    B --> F[PostgreSQL Database]

    D --> G[Redis]
    G --> H[Celery Worker]
    H --> I[Order Dispatch]
    I --> J[Rider]

    J --> K[Rider Location Updates]
    K --> F
    F --> L[SSE Tracking Endpoint]
    L --> A


## 4. Main Components

### FastAPI Backend
Handles HTTP requests, validates input, manages authentication, and exposes REST API endpoints.

### PostgreSQL
Stores application data, including users, restaurants, orders, and related records.

### Redis
Acts as the message broker and result backend for background task processing.

### Celery Worker
Processes asynchronous tasks such as order dispatch and offer-expiry checks without blocking API requests.

### Real-time Tracking
Server-Sent Events (SSE) allow clients to receive order-tracking updates from the backend.

## 5. Database Design

The main conceptual entities are:

| Entity | Responsibility |
|---|---|
| User | Customer, restaurant, and rider account information |
| Restaurant | Restaurant information |
| Order | Customer order and order status |
| Order Item | Items and quantities within an order |
| Rider | Delivery rider information |
| Rider Location | Rider's latest location information |

Relationships:

- A customer can create multiple orders.
- A restaurant can receive multiple orders.
- An order can contain multiple order items.
- A rider can be assigned delivery orders.
- Rider location updates are associated with rider records.

*Note: This is a conceptual data model. Verify entity names and relationships against the actual SQLAlchemy models.*

## 6. Order Processing Flow

1. Customer authenticates using JWT.
2. Customer submits an order request.
3. FastAPI validates the request and checks the idempotency key.
4. The order is stored in PostgreSQL.
5. A background dispatch task is submitted through Celery and Redis.
6. The worker processes the dispatch workflow.
7. Rider location updates are received.
8. Clients receive tracking updates through SSE.

## 7. API Security

- Passwords are stored as hashes.
- JWT access tokens authenticate protected endpoints.
- Refresh tokens support access-token renewal.
- Role-based authorization controls access to protected operations.
- Environment variables are used for sensitive configuration.

## 8. Technical Trade-offs

- FastAPI: Provides asynchronous request handling and automatic API documentation.
- PostgreSQL: Provides relational data storage and transaction support.
- Redis + Celery: Moves background work outside the main API request cycle.
- SSE: Provides server-to-client real-time updates without requiring a WebSocket connection.
- Idempotency: Helps prevent duplicate order creation when clients retry requests.

## 9. Deployment

- API backend: Render
- Background worker: EthioDeploy
- Database: Render PostgreSQL
- Redis: Upstash

Live API: https://tomato-live-ezfc.onrender.com

Swagger Documentation: https://tomato-live-ezfc.onrender.com/docs

## 10. Future Improvements

- Automated integration testing for the complete order lifecycle.
- Improved rider assignment and dispatch optimization.
- Monitoring and structured logging.
- More comprehensive failure handling and retry mechanisms.