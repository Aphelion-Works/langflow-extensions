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
  project?: string | null;
  push: boolean;
  remote: string;
  branch?: string | null;
  api_url: string;
}

export interface AgentBackupSettingsResponse {
  configured: boolean;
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
  status: AgentBackupStatus | null;
}

export interface AgentBackupActionResponse {
  ok: boolean;
  message: string;
  status: AgentBackupStatus;
}

const settingsUrl = () => `${getURL("EXTENSIONS")}/agent-backups`;
const statusUrl = () => `${settingsUrl()}/status`;
const syncUrl = () => `${settingsUrl()}/sync`;
const restoreUrl = () => `${settingsUrl()}/restore`;

export const agentBackupSettingsQueryKey = ["agentBackupSettings"] as const;
export const agentBackupStatusQueryKey = ["agentBackupStatus"] as const;

export const useGetAgentBackupSettings: useQueryFunctionType<
  undefined,
  AgentBackupSettingsResponse
> = (_params, options) => {
  const { query } = UseRequestProcessor();
  return query(
    agentBackupSettingsQueryKey,
    async () => {
      const { data } = await api.get<AgentBackupSettingsResponse>(settingsUrl());
      return data;
    },
    options,
  );
};

export const useSaveAgentBackupSettings: useMutationFunctionType<
  AgentBackupSettings,
  AgentBackupSettings
> = (options) => {
  const { mutate, queryClient } = UseRequestProcessor();
  return mutate(
    async (payload) => {
      const { data } = await api.put<AgentBackupSettings>(settingsUrl(), payload);
      return data;
    },
    {
      ...options,
      onSuccess: (...args) => {
        void queryClient.invalidateQueries({ queryKey: agentBackupSettingsQueryKey });
        options?.onSuccess?.(...args);
      },
    },
  );
};

export const useGetAgentBackupStatus: useQueryFunctionType<
  undefined,
  AgentBackupStatusResponse
> = (_params, options) => {
  const { query } = UseRequestProcessor();
  return query(
    agentBackupStatusQueryKey,
    async () => {
      const { data } = await api.get<AgentBackupStatusResponse>(statusUrl());
      return data;
    },
    options,
  );
};

export const useAgentBackupSync: useMutationFunctionType<
  undefined,
  AgentBackupActionResponse
> = (options) => {
  const { mutate, queryClient } = UseRequestProcessor();
  return mutate(
    async () => {
      const { data } = await api.post<AgentBackupActionResponse>(syncUrl());
      return data;
    },
    {
      ...options,
      onSuccess: (...args) => {
        void queryClient.invalidateQueries({ queryKey: agentBackupStatusQueryKey });
        options?.onSuccess?.(...args);
      },
    },
  );
};

export type AgentBackupRestorePayload = { dryRun: boolean };

export const useAgentBackupRestore: useMutationFunctionType<
  AgentBackupRestorePayload,
  AgentBackupActionResponse
> = (options) => {
  const { mutate, queryClient } = UseRequestProcessor();
  return mutate(
    async ({ dryRun }) => {
      const { data } = await api.post<AgentBackupActionResponse>(
        `${restoreUrl()}?dry_run=${dryRun ? "true" : "false"}`,
      );
      return data;
    },
    {
      ...options,
      onSuccess: (...args) => {
        void queryClient.invalidateQueries({ queryKey: agentBackupStatusQueryKey });
        options?.onSuccess?.(...args);
      },
    },
  );
};