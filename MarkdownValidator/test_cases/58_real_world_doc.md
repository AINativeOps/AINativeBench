# API Documentation

## Overview

This API provides **RESTful** endpoints for managing resources. See the [full documentation](http://api.example.com/docs) for details.

---

## Authentication

All requests require authentication using `Bearer` tokens:

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  https://api.example.com/v1/resource
```

**Important**: Keep your tokens *secure* and never commit them to version control.

---

## Endpoints

### GET /users

Retrieve user list.

**Query Parameters:**

| Parameter | Type | Required | Description |
| --------- | ---- | -------- | ----------- |
| `page` | *integer* | No | Page number (default: 1) |
| `limit` | *integer* | No | Items per page (max: 100) |
| `sort` | *string* | No | Sort field (default: `created_at`) |

**Response:**

```json
{
  "users": [
    {
      "id": 1,
      "name": "John Doe",
      "email": "john@example.com"
    }
  ],
  "pagination": {
    "page": 1,
    "total": 100
  }
}
```

---

### POST /users

Create a new user.

**Request Body:**

```json
{
  "name": "Jane Doe",
  "email": "jane@example.com",
  "password": "secure_password"
}
```

**Important Notes:**

+ Password must be **at least 8 characters**
+ Email must be *valid* and unique
+ Name is ~~optional~~ **required**

**Response:**

> **Success** (201 Created):
> ```json
> {
>   "id": 2,
>   "name": "Jane Doe",
>   "email": "jane@example.com"
> }
> ```

---

## Error Handling

Common error responses:

| Code | Status | Description |
| ---- | ------ | ----------- |
| `400` | **Bad Request** | Invalid input data |
| `401` | **Unauthorized** | Missing or invalid token |
| `404` | **Not Found** | Resource doesn't exist |
| `500` | **Server Error** | Internal error occurred |

**Example error response:**

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Email is required",
    "details": [
      {
        "field": "email",
        "issue": "missing"
      }
    ]
  }
}
```

---

## Code Examples

### JavaScript

```javascript
// Using fetch API
const response = await fetch('https://api.example.com/v1/users', {
  method: 'POST',
  headers: {
    'Authorization': 'Bearer YOUR_TOKEN',
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    name: 'John Doe',
    email: 'john@example.com'
  })
});
```

### Python

```python
import requests

# **Important**: Replace with your actual token
headers = {
    'Authorization': 'Bearer YOUR_TOKEN',
    'Content-Type': 'application/json'
}

response = requests.post(
    'https://api.example.com/v1/users',
    headers=headers,
    json={
        'name': 'John Doe',
        'email': 'john@example.com'
    }
)
```

---

## Additional Resources

+ [API Reference](http://api.example.com/reference) - **Complete** API documentation
+ [Tutorials](http://api.example.com/tutorials) - *Step-by-step* guides
+ [SDKs](http://api.example.com/sdks) - Official client libraries
  - JavaScript/TypeScript SDK
  - Python SDK
  - Ruby SDK

**Support**: Contact us at [support@example.com](mailto:support@example.com)
