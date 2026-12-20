resource "kubernetes_horizontal_pod_autoscaler_v2" "backend" {
  metadata {
    name      = "ai-engineering-api"
    namespace = "default"
  }

  spec {
    min_replicas = 1
    max_replicas = 5

    scale_target_ref {
      api_version = "apps/v1"
      kind        = "Deployment"
      name        = kubernetes_deployment_v1.backend.metadata[0].name
    }

    metric {
      type = "Resource"
      resource {
        name = "cpu"
        target {
          type = "Utilization"
          average_utilization = 70
        }
      }
    }

    metric {
      type = "Resource"
      resource {
        name = "memory"
        target {
          type = "Utilization"
          average_utilization = 80
        }
      }
    }

    behavior {
      scale_up {
        select_policy = "Max"
        stabilization_window_seconds = 30
        policy {
          type = "Pods"
          value = 2
          period_seconds = 30
        }
      }

      scale_down {
        select_policy = "Max"
        stabilization_window_seconds = 300
        policy {
          type = "Pods"
          value = 1
          period_seconds = 60
        }
      }
    }
  }
}
