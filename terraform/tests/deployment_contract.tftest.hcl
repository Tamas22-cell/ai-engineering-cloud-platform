# Mocked plans only; do not connect to a Kubernetes API.
mock_provider "kubernetes" {}

run "deployment_contract" {
  command = plan

  assert {
    condition = (
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].automount_service_account_token == false &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].enable_service_links == false
    )
    error_message = "Backend pods must not receive implicit service-account credentials or service links."
  }

  assert {
    condition = (
      kubernetes_deployment_v1.backend.spec[0].strategy[0].type == "RollingUpdate" &&
      kubernetes_deployment_v1.backend.spec[0].strategy[0].rolling_update[0].max_unavailable == "0" &&
      kubernetes_deployment_v1.backend.spec[0].strategy[0].rolling_update[0].max_surge == "1"
    )
    error_message = "Rollout must preserve the configured availability policy."
  }

  assert {
    condition = (
      kubernetes_deployment_v1.backend.spec[0].revision_history_limit == 5 &&
      kubernetes_deployment_v1.backend.spec[0].progress_deadline_seconds == 300 &&
      kubernetes_deployment_v1.backend.spec[0].min_ready_seconds == 10 &&
      kubernetes_deployment_v1.backend.wait_for_rollout == true
    )
    error_message = "Rollout verification and revision retention must remain configured."
  }

  assert {
    condition = (
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].startup_probe[0].http_get[0].path == "/health/live" &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].liveness_probe[0].http_get[0].path == "/health/live" &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].readiness_probe[0].http_get[0].path == "/health/ready"
    )
    error_message = "Readiness must remain separate from process liveness."
  }

  assert {
    condition = (
      kubernetes_service_v1.backend.spec[0].type == "ClusterIP" &&
      kubernetes_service_v1.backend.spec[0].selector == kubernetes_deployment_v1.backend.spec[0].selector[0].match_labels &&
      kubernetes_service_v1.backend.spec[0].port[0].target_port == kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].port[0].name
    )
    error_message = "Service must remain internal and target the named backend port."
  }

  assert {
    condition = (
      tomap({ for metric in kubernetes_horizontal_pod_autoscaler_v2.backend.spec[0].metric : metric.resource[0].name => metric.resource[0].target[0].average_utilization }) ==
      tomap({ cpu = 70, memory = 80 })
    )
    error_message = "Both configured CPU and memory utilization targets must remain present."
  }

  assert {
    condition = (
      kubernetes_horizontal_pod_autoscaler_v2.backend.spec[0].behavior[0].scale_up[0].stabilization_window_seconds == 30 &&
      kubernetes_horizontal_pod_autoscaler_v2.backend.spec[0].behavior[0].scale_down[0].stabilization_window_seconds == 300
    )
    error_message = "HPA stabilization windows must retain the configured policy."
  }
}


run "container_security_contract" {
  command = plan

  assert {
    condition = (
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].security_context[0].run_as_non_root == true &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].security_context[0].run_as_user == "10001" &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].security_context[0].run_as_group == "10001" &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].security_context[0].privileged == false &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].security_context[0].allow_privilege_escalation == false
    )
    error_message = "Backend container must not be privileged or permit privilege escalation."
  }

  assert {
    condition = (
      toset(kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].security_context[0].capabilities[0].drop) == toset(["ALL"]) &&
      kubernetes_deployment_v1.backend.spec[0].template[0].spec[0].container[0].security_context[0].seccomp_profile[0].type == "RuntimeDefault"
    )
    error_message = "Backend must drop all Linux capabilities and use the runtime default seccomp profile."
  }
}
