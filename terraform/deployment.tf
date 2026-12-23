resource "kubernetes_deployment_v1" "backend" {
  wait_for_rollout = true
  metadata {
    name      = "ai-engineering-api"
    namespace = "default"
    labels    = { app = "ai-engineering-api" }
  }

  spec {
    replicas                  = 1
    revision_history_limit    = 5
    progress_deadline_seconds = 300
    min_ready_seconds         = 10

    strategy {
      type = "RollingUpdate"

      rolling_update {
        max_surge       = "1"
        max_unavailable = "0"
      }
    }

    selector {
      match_labels = {
        app = "ai-engineering-api"
      }
    }

    template {
      metadata {
        labels = {
          app = "ai-engineering-api"
        }
      }

      spec {
        automount_service_account_token = false
        termination_grace_period_seconds = 60
        enable_service_links            = false

        container {
          name              = "api"
          image             = "ai-engineering-api:local"
          image_pull_policy = "IfNotPresent"

          security_context {
            run_as_non_root            = true
            run_as_user                = 10001
            run_as_group               = 10001
            privileged                 = false
            allow_privilege_escalation = false

            capabilities {
              drop = ["ALL"]
            }

            seccomp_profile {
              type = "RuntimeDefault"
            }
          }

          port {
            name           = "http"
            container_port = 8000
          }

          env_from {
            secret_ref {
              name = "ai-engineering-api-secrets"
            }
          }

          env {
            name = "ENVIRONMENT"

            value_from {
              config_map_key_ref {
                name = kubernetes_config_map_v1.backend.metadata[0].name
                key  = "ENVIRONMENT"
              }
            }
          }

          startup_probe {
            http_get {
              path = "/health/live"
              port = "http"
            }
            period_seconds    = 5
            failure_threshold = 30
            timeout_seconds   = 3
          }

          readiness_probe {
            http_get {
              path = "/health/ready"
              port = "http"
            }

            initial_delay_seconds = 10
            period_seconds        = 15
            timeout_seconds       = 5
            failure_threshold     = 3
          }

          liveness_probe {
            http_get {
              path = "/health/live"
              port = "http"
            }

            initial_delay_seconds = 15
            period_seconds        = 20
            timeout_seconds       = 3
            failure_threshold     = 3
          }

          resources {
            requests = {
              cpu    = "100m"
              memory = "256Mi"
            }

            limits = {
              cpu    = "1"
              memory = "1Gi"
            }
          }
        }
      }
    }
  }

  lifecycle {
    ignore_changes = [spec[0].replicas]
  }
}

