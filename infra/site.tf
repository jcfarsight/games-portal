locals {
  s3_origin  = "web"
  api_origin = "api"

  # Amazon's ready-made policies. Their ids are the same in every account.
  caching_disabled       = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
  all_viewer_except_host = "b689b0a8-53d0-40ab-baf2-68738e2966ac"

  # The page itself is on GitHub Pages. Only pages from there may read what's here.
  page_origin = "https://jcfarsight.github.io"
}

resource "aws_cloudfront_origin_access_control" "web" {
  name                              = "games-portal-web"
  origin_access_control_origin_type = "s3"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_origin_access_control" "api" {
  name                              = "games-portal-api"
  origin_access_control_origin_type = "lambda"
  signing_behavior                  = "always"
  signing_protocol                  = "sigv4"
}

resource "aws_cloudfront_function" "login" {
  name    = "games-portal-login"
  runtime = "cloudfront-js-2.0"
  publish = true

  code = templatefile("${path.module}/login.js", {
    login_hash  = var.login_hash
    page_origin = local.page_origin
  })
}

resource "aws_cloudfront_response_headers_policy" "site" {
  name = "games-portal"

  cors_config {
    access_control_allow_credentials = false
    access_control_max_age_sec       = 7200
    origin_override                  = true

    access_control_allow_origins {
      items = [local.page_origin]
    }
    access_control_allow_methods {
      items = ["GET", "POST"]
    }
    access_control_allow_headers {
      items = ["authorization", "content-type", "x-amz-content-sha256"]
    }
  }

  security_headers_config {
    content_security_policy {
      content_security_policy = "default-src 'none'; frame-ancestors 'none'"
      override                = true
    }
    content_type_options {
      override = true
    }
    frame_options {
      frame_option = "DENY"
      override     = true
    }
    referrer_policy {
      referrer_policy = "no-referrer"
      override        = true
    }
    strict_transport_security {
      access_control_max_age_sec = 31536000
      override                   = true
    }
  }

  custom_headers_config {
    items {
      header   = "X-Robots-Tag"
      value    = "noindex, nofollow"
      override = true
    }
  }
}

resource "aws_cloudfront_distribution" "site" {
  comment         = "games-portal"
  enabled         = true
  is_ipv6_enabled = true
  http_version    = "http2and3"
  price_class     = "PriceClass_All" # the only one that includes New Zealand and Australia

  origin {
    origin_id                = local.s3_origin
    domain_name              = aws_s3_bucket.web.bucket_regional_domain_name
    origin_access_control_id = aws_cloudfront_origin_access_control.web.id
  }

  origin {
    origin_id                = local.api_origin
    domain_name              = "${aws_lambda_function_url.api.url_id}.lambda-url.${var.region}.on.aws"
    origin_access_control_id = aws_cloudfront_origin_access_control.api.id

    custom_origin_config {
      http_port              = 80
      https_port             = 443
      origin_protocol_policy = "https-only"
      origin_ssl_protocols   = ["TLSv1.2"]
    }
  }

  # The lists and covers. Nothing is cached at the edge, so a hidden or removed picture is
  # gone from there straight away.
  default_cache_behavior {
    target_origin_id           = local.s3_origin
    allowed_methods            = ["GET", "HEAD", "OPTIONS"]
    cached_methods             = ["GET", "HEAD"]
    viewer_protocol_policy     = "https-only"
    compress                   = true
    cache_policy_id            = local.caching_disabled
    response_headers_policy_id = aws_cloudfront_response_headers_policy.site.id

    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.login.arn
    }
  }

  ordered_cache_behavior {
    path_pattern               = "/api/*"
    target_origin_id           = local.api_origin
    allowed_methods            = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods             = ["GET", "HEAD"]
    viewer_protocol_policy     = "https-only"
    compress                   = true
    cache_policy_id            = local.caching_disabled
    origin_request_policy_id   = local.all_viewer_except_host
    response_headers_policy_id = aws_cloudfront_response_headers_policy.site.id

    function_association {
      event_type   = "viewer-request"
      function_arn = aws_cloudfront_function.login.arn
    }
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}
