# Checks the plan without an AWS account. The mock providers stand in for AWS.

mock_provider "aws" {
  mock_resource "aws_cloudfront_distribution" {
    defaults = {
      arn         = "arn:aws:cloudfront::123456789012:distribution/TEST"
      domain_name = "test.cloudfront.net"
    }
  }
  mock_resource "aws_cloudfront_function" {
    defaults = { arn = "arn:aws:cloudfront::123456789012:function/games-portal-login" }
  }
  mock_resource "aws_s3_bucket" {
    defaults = {
      arn                         = "arn:aws:s3:::test-bucket"
      bucket_regional_domain_name = "test-bucket.s3.ap-southeast-2.amazonaws.com"
    }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/test" }
  }
  mock_resource "aws_lambda_function" {
    defaults = { arn = "arn:aws:lambda:ap-southeast-2:123456789012:function:test" }
  }
  mock_resource "aws_cloudwatch_log_group" {
    defaults = { arn = "arn:aws:logs:ap-southeast-2:123456789012:log-group:test" }
  }
}

variables {
  account_id = "123456789012"
  login_hash = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
}

run "everything_in_aws_is_behind_the_login" {
  assert {
    condition = alltrue([
      for behaviour in concat(
        [for one in aws_cloudfront_distribution.site.default_cache_behavior : one],
        [for one in aws_cloudfront_distribution.site.ordered_cache_behavior : one],
      ) :
      length([
        for link in behaviour.function_association : link
        if link.event_type == "viewer-request" && link.function_arn == aws_cloudfront_function.login.arn
      ]) == 1
    ])
    error_message = "Every path must run the login function."
  }

  assert {
    condition = (
      aws_cloudfront_function.login.publish &&
      strcontains(aws_cloudfront_function.login.code, "answer(401,") &&
      strcontains(aws_cloudfront_function.login.code, var.login_hash)
    )
    error_message = "The login function must hold the login's hash."
  }
}

run "nothing_is_public" {
  assert {
    condition = alltrue([
      for block in [aws_s3_bucket_public_access_block.web, aws_s3_bucket_public_access_block.state] :
      block.block_public_acls && block.block_public_policy && block.ignore_public_acls && block.restrict_public_buckets
    ])
    error_message = "Both buckets must block public access."
  }

  assert {
    condition     = aws_lambda_function_url.api.authorization_type == "AWS_IAM"
    error_message = "The API must refuse anyone but CloudFront."
  }

  assert {
    condition = alltrue([
      for statement in jsondecode(aws_s3_bucket_policy.web.policy).Statement :
      statement.Condition.StringEquals["AWS:SourceArn"] == aws_cloudfront_distribution.site.arn
    ])
    error_message = "Only this site may read the bucket."
  }
}

run "only_the_page_may_read_the_answers" {
  assert {
    condition = (
      one(aws_cloudfront_response_headers_policy.site.cors_config[0].access_control_allow_origins[0].items) == "https://jcfarsight.github.io" &&
      aws_cloudfront_response_headers_policy.site.cors_config[0].origin_override &&
      strcontains(aws_cloudfront_function.login.code, "'https://jcfarsight.github.io'")
    )
    error_message = "Browsers must keep the answers from every other website."
  }

  assert {
    condition = alltrue([
      for behaviour in concat(
        [for one in aws_cloudfront_distribution.site.default_cache_behavior : one],
        [for one in aws_cloudfront_distribution.site.ordered_cache_behavior : one],
      ) :
      behaviour.response_headers_policy_id == aws_cloudfront_response_headers_policy.site.id &&
      contains(behaviour.allowed_methods, "OPTIONS")
    ])
    error_message = "Every path must send the policy, and let the browser ask first."
  }
}

run "a_hidden_picture_is_not_kept_at_the_edge" {
  assert {
    condition = alltrue([
      for behaviour in concat(
        [for one in aws_cloudfront_distribution.site.default_cache_behavior : one],
        [for one in aws_cloudfront_distribution.site.ordered_cache_behavior : one],
      ) :
      behaviour.cache_policy_id == local.caching_disabled
    ])
    error_message = "Lists, covers and the API must not be cached."
  }
}

run "the_buttons_can_save_only_two_things" {
  assert {
    condition = alltrue([
      for statement in jsondecode(aws_iam_role_policy.function["api"].policy).Statement :
      !strcontains(jsonencode(statement.Action), "s3:PutObject") ||
      jsonencode(statement.Resource) == jsonencode(["${aws_s3_bucket.state.arn}/hidden/*"]) ||
      jsonencode(statement.Resource) == jsonencode(["${aws_s3_bucket.web.arn}/data/research.json"])
    ])
    error_message = "The API may save the hidden list and the research, and nothing else."
  }
}

run "a_missing_login_is_refused" {
  command = plan

  variables {
    login_hash = ""
  }

  expect_failures = [var.login_hash]
}
