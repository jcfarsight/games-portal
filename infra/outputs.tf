output "address" {
  value = "https://${aws_cloudfront_distribution.site.domain_name}"
}

output "collector" {
  value = aws_lambda_function.function["collector"].function_name
}
