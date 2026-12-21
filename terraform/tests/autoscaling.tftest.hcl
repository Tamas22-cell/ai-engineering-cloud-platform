# Offline plan tests only; never contact an actual Kubernetes cluster.
mock_provider "kubernetes" {}

run "autoscaling_safety" {
  command = plan

  assert {
    condition = (
      kubernetes_horizontal_pod_autoscaler_v2.backend.spec[0].min_replicas == 1 &&
      kubernetes_horizontal_pod_autoscaler_v2.backend.spec[0].max_replicas == 5
    )
    error_message = "HPA must preserve the bounded 1–5 replica policy."
  }

  assert {
    condition = (
      kubernetes_horizontal_pod_autoscaler_v2.backend.spec[0].scale_target_ref[0].name ==
      kubernetes_deployment_v1.backend.metadata[0].name
    )
    error_message = "HPA must target the managed backend deployment."
  }

  assert {
    condition = kubernetes_pod_disruption_budget_v1.backend.spec[0].min_available == "1"
    error_message = "PDB must protect one available replica during voluntary evictions."
  }

  assert {
    condition = (
      kubernetes_pod_disruption_budget_v1.backend.spec[0].selector[0].match_labels ==
      kubernetes_deployment_v1.backend.spec[0].selector[0].match_labels
    )
    error_message = "PDB and deployment selectors must match."
  }

  assert {
    condition = (
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].resources[0].requests["cpu"] == "100m" &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].resources[0].requests["memory"] == "256Mi"
    )
    error_message = "HPA resource utilization requires CPU and memory requests."
  }
}
