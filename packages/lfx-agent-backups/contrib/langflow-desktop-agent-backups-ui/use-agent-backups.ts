import type {
  useMutationFunctionType,
  useQueryFunctionType,
} from "@/types/api";
import { api } from "../../api";
import { getURL } from "../../helpers/constants";
import { UseRequestProcessor } from "../../services/request-processor";

export interface AgentBackupSettings {
  repo: string;
  flows_dir: string;
  providers_registry?: string | null;
  push: boolean;
  remote: string;
  branch?: string | null;
  api_url: string;
}

export interface AgentBackupSettingsResponse {
  configured: boolean;
  project_id: string;
  settings: AgentBackupSettings | null;
}

export interface ExportLine {
  flow_id: string;
  name: string;
  path: string;
  status: string;
}

export interface AgentBackupStatus {
  updated_at: string;
  ok: boolean;
  message: string;
  committed?: boolean | null;
  exports: ExportLine[];
  restores: Array<{ flow_id: string; path: string; status: string }>;
  action: string;
}

export interface AgentBackupStatusResponse {
  project_id: string;
  status: AgentBackupStatus | null;
}

export interface AgentBackupActionResponse {
  ok: boolean;
  message: string;
  status: AgentBackupStatus;
}

const baseUrl = (projectId: string) =>
  `${getURL("EXTENSIONS")}/projects/${projectId}/agent-backups`;

export const agentBackupSettingsQueryKey = (projectId: string) =>
  ["agentBackupSettings", projectId] as const;

export const agentBackupStatusQueryKey = (projectId: string) =>
  ["agentBackupStatus", projectId] as const;

export const useGetAgentBackupSettings: useQueryFunctionType<
  { projectId: string },
  AgentBackupSettingsResponse
> = (params, options) => {
  const { query } = UseRequestProcessor();
  const projectId = params?.projectId ?? "";
  return query(
    agentBackupSettingsQueryKey(projectId),
    async () => {
      const { data } = await api.get<AgentBackupSettingsResponse>(
        baseUrl(projectId),
      );
      return data;
    },
    { ...options, enabled: Boolean(projectId) && (options?.enabled ?? true) },
  );
};

export const useSaveAgentBackupSettings: useMutationFunctionType<
  { projectId: string; settings: AgentBackupSettings },
  AgentBackupSettings
> = (options) => {
  const { mutate, queryClient } = UseRequestProcessor();
  return mutate(
    async ({ projectId, settings }) => {
      const { data } = await api.put<AgentBackupSettings>(
        baseUrl(projectId),
        settings,
      );
      return data;
    },
    {
      ...options,
      onSuccess: (...args) => {
        const projectId = args[1]?.projectId;
        if (projectId) {
          void queryClient.invalidateQueries({
            queryKey: agentBackupSettingsQueryKey(projectId),
          });
        }
        options?.onSuccess?.(...args);
      },
    },
  );
};

export const useGetAgentBackupStatus: useQueryFunctionType<
  { projectId: string },
  AgentBackupStatusResponse
> = (params, options) => {
  const { query } = UseRequestProcessor();
  const projectId = params?.projectId ?? "";
  return query(
    agentBackupStatusQueryKey(projectId),
    async () => {
      const { data } = await api.get<AgentBackupStatusResponse>(
        `${baseUrl(projectId)}/status`,
      );
      return data;
    },
    { ...options, enabled: Boolean(projectId) && (options?.enabled ?? true) },
  );
};

export const useAgentBackupSync: useMutationFunctionType<
  { projectId: string },
  AgentBackupActionResponse
> = (options) => {
  const { mutate, queryClient } = UseRequestProcessor();
  return mutate(
    async ({ projectId }) => {
      const { data } = await api.post<AgentBackupActionResponse>(
        `${baseUrl(projectId)}/sync`,
      );
      return data;
    },
    {
      ...options,
      onSuccess: (...args) => {
        const projectId = args[1]?.projectId;
        if (projectId) {
          void queryClient.invalidateQueries({
            queryKey: agentBackupStatusQueryKey(projectId),
          });
        }
        options?.onSuccess?.(...args);
      },
    },
  );
};

export type AgentBackupRestorePayload = { projectId: string; dryRun: boolean };

export const useAgentBackupRestore: useMutationFunctionType<
  AgentBackupRestorePayload,
  AgentBackupActionResponse
> = (options) => {
  const { mutate, queryClient } = UseRequestProcessor();
  return mutate(
    async ({ projectId, dryRun }) => {
      const { data } = await api.post<AgentBackupActionResponse>(
        `${baseUrl(projectId)}/restore?dry_run=${dryRun ? "true" : "false"}`,
      );
      return data;
    },
    {
      ...options,
      onSuccess: (...args) => {
        const projectId = args[1]?.projectId;
        if (projectId) {
          void queryClient.invalidateQueries({
            queryKey: agentBackupStatusQueryKey(projectId),
          });
        }
        options?.onSuccess?.(...args);
      },
    },
  );
};