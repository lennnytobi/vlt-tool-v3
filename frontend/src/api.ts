import axios from 'axios';

const API_URL = "/api";

export interface Lead {
    id: number;
    name: string;
    lat: number;
    lon: number;
    address?: string;
    state?: string;
    score: number;
    status: 'offen' | 'fertig';
    substation_proximity?: 'sehr_schlecht' | 'schlecht' | 'okay' | 'gut' | 'sehr_gut';
    solar_potential_kwh_per_kwp?: number;
    website?: string;
    phone?: string;
    industry?: string;

    // Qualification
    lead_types: string[]; // V6 Multi-select
    roof_size_m2?: number;
    roof_size_approved: boolean;
    storage_potential: boolean; // Keep for backend compatibility/logic, even if UI shows text

    pv_existing?: 'not_existing' | 'existing_storage' | 'existing_other' | 'unklar';
    notes?: string;
}

export interface ImportBatch {
    id: number;
    filename: string;
    imported_at: string;
    lead_count: number;
}

export interface PaginatedLeads {
    items: Lead[];
    total: number;
    page: number;
    page_size: number;
    total_pages: number;
}

export interface Stats {
    total_leads: number;
    done_leads: number;
    open_leads: number;
    avg_score: number;
    coverage: Record<string, number>;
    roof_distribution: Record<string, number>;
    score_distribution: Record<string, number>;
    top_industries: Record<string, number>;
    all_industries: Record<string, number>;
    lead_type_distribution: Record<string, number>;
}

export const getStats = async (): Promise<Stats> => {
    const res = await axios.get(`${API_URL}/stats`);
    return res.data;
};

export interface GetLeadsParams {
    page?: number;
    pageSize?: number;
    search?: string;
    status?: string;
    state?: string;
    sort?: string;
}

export const getLeads = async (params: GetLeadsParams = {}): Promise<PaginatedLeads> => {
    const { page = 1, pageSize = 10, search = "", status = "", state = "", sort = "created_desc" } = params;
    const res = await axios.get(`${API_URL}/leads`, {
        params: { page, page_size: pageSize, search, status, state, sort } // Map pageSize -> page_size
    });
    return res.data;
};

export const getLead = async (id: number): Promise<Lead> => {
    const res = await axios.get(`${API_URL}/leads/${id}`);
    return res.data;
};

export const updateLead = async (id: number, data: Partial<Lead>, compile_score = false): Promise<Lead> => {
    const res = await axios.patch(`${API_URL}/leads/${id}`, data, {
        params: { compile_score }
    });
    return res.data;
};

export const importLeads = async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await axios.post(`${API_URL}/leads/import`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
    });
    return res.data;
};

export const getImportBatches = async (): Promise<ImportBatch[]> => {
    const res = await axios.get(`${API_URL}/imports`);
    return res.data;
};

export const deleteImportBatch = async (id: number): Promise<void> => {
    await axios.delete(`${API_URL}/imports/${id}`);
};

export const previewImport = async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    const res = await axios.post<{ headers: string[], preview_rows: any[], total_rows: number }>(`${API_URL}/leads/import/preview`, formData);
    return res.data;
};

export const processImport = async (file: File, mapping: Record<string, string>) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('mapping', JSON.stringify(mapping));
    const res = await axios.post(`${API_URL}/leads/import/process`, formData);
    return res.data;
};

export interface ExportParams {
    status?: string;
    state?: string;
    search?: string;
    format: 'csv' | 'xlsx';
    columns: string[];
}

export const exportLeads = async (params: ExportParams) => {
    const res = await axios.post(`${API_URL}/leads/export`, params, {
        responseType: 'blob' // Important for binary files
    });

    // Trigger download
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement('a');
    link.href = url;
    const ext = params.format === 'csv' ? 'csv' : 'xlsx';
    link.setAttribute('download', `leads_export.${ext}`);
    document.body.appendChild(link);
    link.click();
    link.remove();
};
