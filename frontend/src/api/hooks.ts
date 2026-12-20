import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import apiClient from './client';
import type {
  Project, ProjectSummary, ProjectCreate,
  Job, DetectedParameters, AnalysisResult, SyncWord,
  DemodRequest, DeinterleaveRequest, FECDecodeRequest, CorrelateRequest,
  Token, User,
} from '../types';

// ─── Auth ─────────────────────────────────────────────────────────────────────
export const useLogin = () => {
  return useMutation({
    mutationFn: async (creds: { email: string; password: string }): Promise<Token> => {
      const form = new FormData();
      form.append('username', creds.email);
      form.append('password', creds.password);
      const res = await apiClient.post('/api/auth/login', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      return res.data;
    },
    onSuccess: (data) => {
      localStorage.setItem('iqwave_token', data.access_token);
    },
  });
};

export const useRegister = () =>
  useMutation({
    mutationFn: async (creds: { email: string; password: string }): Promise<User> => {
      const res = await apiClient.post('/api/auth/register', creds);
      return res.data;
    },
  });

export const useMe = () =>
  useQuery<User>({
    queryKey: ['me'],
    queryFn: async () => (await apiClient.get('/api/auth/me')).data,
    retry: false,
  });

// ─── Projects ─────────────────────────────────────────────────────────────────
export const useProjects = () =>
  useQuery<ProjectSummary[]>({
    queryKey: ['projects'],
    queryFn: async () => (await apiClient.get('/api/projects')).data,
  });

export const useProject = (id: string) =>
  useQuery<Project>({
    queryKey: ['project', id],
    queryFn: async () => (await apiClient.get(`/api/projects/${id}`)).data,
    enabled: !!id,
  });

export const useCreateProject = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: ProjectCreate): Promise<Project> => {
      const res = await apiClient.post('/api/projects', payload);
      return res.data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['projects'] }),
  });
};

export const useUploadFile = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({
      projectId, file, meta,
    }: {
      projectId: string;
      file: File;
      meta?: Partial<ProjectCreate>;
    }): Promise<Project> => {
      const form = new FormData();
      form.append('file', file);
      if (meta?.name) form.append('name', meta.name);
      if (meta?.known_center_freq != null) form.append('known_center_freq', String(meta.known_center_freq));
      if (meta?.known_sample_rate != null) form.append('known_sample_rate', String(meta.known_sample_rate));
      if (meta?.notes) form.append('notes', meta.notes);
      const res = await apiClient.post(`/api/projects/${projectId}/upload`, form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      return res.data;
    },
    onSuccess: (_, vars) => {
      qc.invalidateQueries({ queryKey: ['project', vars.projectId] });
      qc.invalidateQueries({ queryKey: ['projects'] });
    },
  });
};

export const useDeleteProject = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => {
      await apiClient.delete(`/api/projects/${id}`);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['projects'] }),
  });
};

// ─── Analysis pipeline ────────────────────────────────────────────────────────
export const useStartAnalysis = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (projectId: string): Promise<Job> => {
      const res = await apiClient.post(`/api/projects/${projectId}/analyze`);
      return res.data;
    },
    onSuccess: (_, id) => qc.invalidateQueries({ queryKey: ['project', id] }),
  });
};

export const useStartDemod = () =>
  useMutation({
    mutationFn: async ({ projectId, params }: { projectId: string; params: DemodRequest }): Promise<Job> => {
      const res = await apiClient.post(`/api/projects/${projectId}/demodulate`, params);
      return res.data;
    },
  });

export const useStartIdentify = () =>
  useMutation({
    mutationFn: async ({ projectId, params }: { projectId: string; params?: { max_candidates?: number } }): Promise<Job> => {
      const res = await apiClient.post(`/api/projects/${projectId}/identify`, params ?? {});
      return res.data;
    },
  });

export const useStartDeinterleave = () =>
  useMutation({
    mutationFn: async ({ projectId, params }: { projectId: string; params: DeinterleaveRequest }): Promise<Job> => {
      const res = await apiClient.post(`/api/projects/${projectId}/deinterleave`, params);
      return res.data;
    },
  });

export const useStartFECDecode = () =>
  useMutation({
    mutationFn: async ({ projectId, params }: { projectId: string; params: FECDecodeRequest }): Promise<Job> => {
      const res = await apiClient.post(`/api/projects/${projectId}/fec-decode`, params);
      return res.data;
    },
  });

export const useStartCorrelate = () =>
  useMutation({
    mutationFn: async ({ projectId, params }: { projectId: string; params: CorrelateRequest }): Promise<Job> => {
      const res = await apiClient.post(`/api/projects/${projectId}/correlate`, params);
      return res.data;
    },
  });

// ─── Results & Parameters ─────────────────────────────────────────────────────
export const useDetectedParameters = (projectId: string) =>
  useQuery<DetectedParameters | null>({
    queryKey: ['detected-params', projectId],
    queryFn: async () => {
      const res = await apiClient.get(`/api/projects/${projectId}/parameters`);
      return res.data;
    },
    enabled: !!projectId,
  });

export const useSpectrogram = (projectId: string, enabled: boolean) =>
  useQuery({
    queryKey: ['spectrogram', projectId],
    queryFn: async () => (await apiClient.get(`/api/projects/${projectId}/spectrogram`)).data,
    enabled: enabled && !!projectId,
  });

export const useAnalysisResults = (projectId: string) =>
  useQuery<AnalysisResult[]>({
    queryKey: ['results', projectId],
    queryFn: async () => (await apiClient.get(`/api/projects/${projectId}/results`)).data,
    enabled: !!projectId,
  });

export const useJob = (jobId: string | null) =>
  useQuery<Job>({
    queryKey: ['job', jobId],
    queryFn: async () => (await apiClient.get(`/api/jobs/${jobId}`)).data,
    enabled: !!jobId,
    refetchInterval: (q) => {
      const status = q.state.data?.status;
      return status === 'processing' || status === 'queued' ? 3000 : false;
    },
  });

// ─── Sync Words ───────────────────────────────────────────────────────────────
export const useSyncWords = () =>
  useQuery<SyncWord[]>({
    queryKey: ['sync-words'],
    queryFn: async () => (await apiClient.get('/api/sync-words')).data,
  });

export const useCreateSyncWord = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: { name: string; bit_pattern: string; description?: string }): Promise<SyncWord> => {
      const res = await apiClient.post('/api/sync-words', payload);
      return res.data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['sync-words'] }),
  });
};

export const useDeleteSyncWord = () => {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => { await apiClient.delete(`/api/sync-words/${id}`); },
    onSuccess: () => qc.invalidateQueries({ queryKey: ['sync-words'] }),
  });
};
