resource "kubernetes_deployment_v1" "backend" {
  wait_for_rollout = true
  metadata {
    name      = "ai-engineering-api"
    namespace = "default"
    labels    = { app = "ai-engineering-api" }
  }

  spec {
    replicas = 1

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
        enable_service_links            = false

        container {
          name              = "api"
          image             = "ai-engineering-api:local"
          image_pull_policy = "IfNotPresent"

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

          readiness_probe {
            http_get {
              path = "/health/ready"
              port = "http"
            }

            initial_delay_seconds = 10
            period_seconds        = 15
          }

          liveness_probe {
            http_get {
              path = "/health/live"
              port = "http"
            }

            initial_delay_seconds = 15
            period_seconds        = 20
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

