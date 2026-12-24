{{- define "app.labels" -}}
app.kubernetes.io/name: {{ .Values.name }}
app.kubernetes.io/part-of: kampus-paas
kampus/owner: {{ .Values.owner }}
{{- end }}

{{- define "app.selector" -}}
app.kubernetes.io/name: {{ .Values.name }}
{{- end }}

{{- define "app.plan" -}}
{{- $plan := get .Values.plans .Values.plan -}}
{{- if not $plan -}}
{{- fail (printf "plan %q tidak ada" .Values.plan) -}}
{{- end -}}
{{- if gt (int .Values.replicas) (int $plan.maxReplicas) -}}
{{- fail (printf "plan %s maksimal %d replika" .Values.plan (int $plan.maxReplicas)) -}}
{{- end -}}
{{- toYaml $plan -}}
{{- end }}
