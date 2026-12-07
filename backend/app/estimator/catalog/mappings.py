"""Component type -> human-readable provider service name.

Names are descriptive labels for output and documentation; pricing lookups
use the Retail Prices API serviceName/productName, not these strings.
"""

SERVICE_MAP: dict[str, dict[str, str]] = {
    "web": {
        "azure": "App Service",
        "aws": "Elastic Beanstalk (EC2)",
        "gcp": "Cloud Run",
    },
    "api": {
        "azure": "App Service",
        "aws": "Elastic Beanstalk (EC2)",
        "gcp": "Cloud Run",
    },
    "container": {
        "azure": "Azure Kubernetes Service (AKS)",
        "aws": "Amazon Elastic Kubernetes Service (EKS)",
        "gcp": "Google Kubernetes Engine (GKE)",
    },
    "serverless": {
        "azure": "Azure Functions",
        "aws": "AWS Lambda",
        "gcp": "Cloud Functions",
    },
    "sql_db": {
        "azure": "Azure SQL Database / Azure Database for PostgreSQL Flexible Server",
        "aws": "Amazon RDS",
        "gcp": "Cloud SQL",
    },
    "nosql_db": {
        "azure": "Azure Cosmos DB",
        "aws": "Amazon DynamoDB",
        "gcp": "Firestore",
    },
    "cache": {
        "azure": "Azure Cache for Redis",
        "aws": "Amazon ElastiCache",
        "gcp": "Memorystore for Redis",
    },
    "queue": {
        "azure": "Azure Service Bus",
        "aws": "Amazon SQS",
        "gcp": "Pub/Sub",
    },
    "object_storage": {
        "azure": "Azure Blob Storage",
        "aws": "Amazon S3",
        "gcp": "Cloud Storage",
    },
    "cdn": {
        "azure": "Azure Front Door",
        "aws": "Amazon CloudFront",
        "gcp": "Cloud CDN",
    },
    "load_balancer": {
        "azure": "Azure Load Balancer / Application Gateway",
        "aws": "Elastic Load Balancing",
        "gcp": "Cloud Load Balancing",
    },
    "egress": {
        "azure": "Bandwidth",
        "aws": "Data Transfer Out",
        "gcp": "Network Egress",
    },
}
