resource "kubernetes_pod_disruption_budget_v1" "backend" {
  metadata {
    name      = "ai-engineering-api-pdb"
    namespace = "default"
  }

  spec {
    min_available = "1"

    selector {
      match_labels = {
        app = "ai-engineering-api"
      }
    }
  }
}
