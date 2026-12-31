locals {
  key_prefix = "/games-portal"

  # The keys themselves are put into AWS by scripts/setup.mjs. Terraform only knows
  # their names, so they never end up in its state file.
  key_arns = [
    for name in ["steam-key", "steam-id", "itad-key"] :
    "arn:aws:ssm:${var.region}:${var.account_id}:parameter${local.key_prefix}/${name}"
  ]

  functions = {
    collector = {
      memory  = 512
      timeout = 900
      statements = [
        {
          Effect   = "Allow"
          Action   = "s3:ListBucket"
          Resource = [aws_s3_bucket.web.arn, aws_s3_bucket.state.arn]
        },
        {
          Effect   = "Allow"
          Action   = ["s3:GetObject", "s3:PutObject"]
          Resource = ["${aws_s3_bucket.web.arn}/data/*", "${aws_s3_bucket.state.arn}/state/*"]
        },
        {
          Effect   = "Allow"
          Action   = ["s3:PutObject", "s3:DeleteObject"]
          Resource = ["${aws_s3_bucket.web.arn}/covers/*"]
        },
        {
          Effect   = "Allow"
          Action   = "s3:DeleteObject"
          Resource = ["${aws_s3_bucket.web.arn}/data/left/*"]
        },
        {
          Effect   = "Allow"
          Action   = "ssm:GetParameters"
          Resource = local.key_arns
        },
      ]
    }
    api = {
      memory  = 256
      timeout = 10
      statements = [
        {
          Effect    = "Allow"
          Action    = "s3:ListBucket"
          Resource  = [aws_s3_bucket.web.arn]
          Condition = { StringLike = { "s3:prefix" = "covers/*" } }
        },
        {
          Effect    = "Allow"
          Action    = "s3:ListBucket"
          Resource  = [aws_s3_bucket.state.arn]
          Condition = { StringLike = { "s3:prefix" = "hidden/*" } }
        },
        {
          Effect   = "Allow"
          Action   = ["s3:PutObject", "s3:DeleteObject"]
          Resource = ["${aws_s3_bucket.state.arn}/hidden/*"]
        },
        {
          Effect   = "Allow"
          Action   = "s3:DeleteObject"
          Resource = ["${aws_s3_bucket.web.arn}/covers/*"]
        },
        {
          Effect   = "Allow"
          Action   = "s3:PutObject"
          Resource = ["${aws_s3_bucket.web.arn}/data/research.json"]
        },
      ]
    }
  }

  # New Zealand time. Epic changes its free games at about 5 AM in summer, and earlier
  # in winter, so the first run of the day comes after that.
  schedules = {
    games   = "cron(20 5,11,17,23 * * ? *)"
    library = "cron(0 2 * * ? *)"
    # Works from the list that library publishes, which takes 15 minutes at most.
    left = "cron(30 2 * * ? *)"
  }
}

data "archive_file" "code" {
  for_each    = local.functions
  type        = "zip"
  source_dir  = "${path.module}/../${each.key}"
  output_path = "${path.module}/build/${each.key}.zip"
  excludes    = ["**/__pycache__/**"]
}

resource "aws_cloudwatch_log_group" "function" {
  for_each          = local.functions
  name              = "/aws/lambda/games-portal-${each.key}"
  retention_in_days = 30
}

resource "aws_iam_role" "function" {
  for_each = local.functions
  name     = "games-portal-${each.key}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "function" {
  for_each = local.functions
  name     = "what-it-may-do"
  role     = aws_iam_role.function[each.key].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat(each.value.statements, [{
      Effect   = "Allow"
      Action   = ["logs:CreateLogStream", "logs:PutLogEvents"]
      Resource = ["${aws_cloudwatch_log_group.function[each.key].arn}:*"]
    }])
  })
}

resource "aws_lambda_function" "function" {
  for_each         = local.functions
  function_name    = "games-portal-${each.key}"
  role             = aws_iam_role.function[each.key].arn
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "handler.handler"
  filename         = data.archive_file.code[each.key].output_path
  source_code_hash = data.archive_file.code[each.key].output_base64sha256
  memory_size      = each.value.memory
  timeout          = each.value.timeout
  depends_on       = [aws_iam_role_policy.function]

  environment {
    variables = merge(
      {
        WEB_BUCKET   = aws_s3_bucket.web.id
        STATE_BUCKET = aws_s3_bucket.state.id
      },
      each.key == "collector" ? { KEY_PREFIX = local.key_prefix } : {},
    )
  }
}

# The address behind the page's buttons. Only this site's CloudFront may call it.

resource "aws_lambda_function_url" "api" {
  function_name      = aws_lambda_function.function["api"].function_name
  authorization_type = "AWS_IAM"
}

resource "aws_lambda_permission" "site_calls_api_url" {
  statement_id           = "SiteCallsUrl"
  action                 = "lambda:InvokeFunctionUrl"
  function_name          = aws_lambda_function.function["api"].function_name
  function_url_auth_type = "AWS_IAM"
  principal              = "cloudfront.amazonaws.com"
  source_arn             = aws_cloudfront_distribution.site.arn
}

# AWS asks for both permissions since October 2025.
resource "aws_lambda_permission" "site_calls_api" {
  statement_id  = "SiteCallsFunction"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.function["api"].function_name
  principal     = "cloudfront.amazonaws.com"
  source_arn    = aws_cloudfront_distribution.site.arn
}

# The schedule

resource "aws_iam_role" "schedule" {
  name = "games-portal-schedule"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "scheduler.amazonaws.com" }
      Action    = "sts:AssumeRole"
      Condition = { StringEquals = { "aws:SourceAccount" = var.account_id } }
    }]
  })
}

resource "aws_iam_role_policy" "schedule" {
  name = "start-the-collector"
  role = aws_iam_role.schedule.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "lambda:InvokeFunction"
      Resource = aws_lambda_function.function["collector"].arn
    }]
  })
}

resource "aws_scheduler_schedule" "collector" {
  for_each                     = local.schedules
  name                         = "games-portal-${each.key}"
  schedule_expression          = each.value
  schedule_expression_timezone = "Pacific/Auckland"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = aws_lambda_function.function["collector"].arn
    role_arn = aws_iam_role.schedule.arn
    input    = jsonencode({ job = each.key })
  }
}

# One more try after a crash. After that, the next scheduled run picks up.
resource "aws_lambda_function_event_invoke_config" "collector" {
  function_name                = aws_lambda_function.function["collector"].function_name
  maximum_retry_attempts       = 1
  maximum_event_age_in_seconds = 3600
}
