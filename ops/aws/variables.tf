variable "aws_region" {
  description = "AWS region for the private video bucket."
  type        = string
  default     = "eu-west-1"
}

variable "media_bucket_name" {
  description = "Globally unique S3 bucket name for video and media objects."
  type        = string
}

variable "application_origin" {
  description = "HTTPS origin allowed to read HLS resources through CloudFront."
  type        = string
}

variable "cloudfront_public_key_pem" {
  description = "Public key PEM used by the CloudFront trusted key group."
  type        = string
}
