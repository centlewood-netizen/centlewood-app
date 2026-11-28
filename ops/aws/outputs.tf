output "media_bucket_name" {
  value       = aws_s3_bucket.media.bucket
  description = "Set AWS_STORAGE_BUCKET_NAME to this value."
}

output "cloudfront_domain_name" {
  value       = aws_cloudfront_distribution.media.domain_name
  description = "CloudFront hostname; access requires a signed URL or cookie."
}

output "cloudfront_key_pair_id" {
  value       = aws_cloudfront_public_key.media.id
  description = "Used by the application to sign CloudFront viewer requests."
}
