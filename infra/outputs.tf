output "address" {
  value = "https://${aws_cloudfront_distribution.site.domain_name}"
}

output "web_bucket" {
  value = aws_s3_bucket.web.id
}

output "collector" {
  value = aws_lambda_function.function["collector"].function_name
}
