variable "enable_version_routing" {
  description = "Lambdaの公開バージョンをliveエイリアス経由で呼び出す"
  type        = bool
  default     = false
}

variable "stable_version" {
  description = "liveが主に指すバージョン。未指定なら最新を使う"
  type        = string
  default     = null

  validation {
    condition     = var.stable_version == null || can(regex("^[1-9][0-9]*$", var.stable_version))
    error_message = "stable_versionには公開バージョンの番号を指定してください。"
  }
}

variable "canary_weight" {
  description = "最新版に振り分ける割合"
  type        = number
  default     = 0

  validation {
    condition     = var.canary_weight >= 0 && var.canary_weight < 1 && (var.canary_weight == 0 || var.enable_version_routing)
    error_message = "canary_weightは0以上1未満とし、重みを指定するときはエイリアスを有効にしてください。"
  }
}

resource "aws_lambda_alias" "live" {
  count            = var.enable_version_routing ? 1 : 0
  name             = "live"
  function_name    = aws_lambda_function.chat.function_name
  function_version = coalesce(var.stable_version, aws_lambda_function.chat.version)

  dynamic "routing_config" {
    for_each = var.canary_weight > 0 ? [var.canary_weight] : []
    content {
      additional_version_weights = {
        (aws_lambda_function.chat.version) = routing_config.value
      }
    }
  }

  lifecycle {
    precondition {
      condition     = var.canary_weight == 0 || (var.stable_version != null && var.stable_version != aws_lambda_function.chat.version)
      error_message = "カナリアを有効にするときは、最新とは異なる安定版を指定してください。"
    }
  }
}

output "chat_lambda_latest_version" {
  value = var.enable_version_routing ? aws_lambda_function.chat.version : null
}
