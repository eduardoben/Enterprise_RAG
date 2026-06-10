import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';

type Document = {
  filename: string;
  size: number;
  ingested: boolean;
  status: string;
};

interface SidebarProps {
  scenario: string;
  setScenario: (scenario: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ scenario, setScenario }) => {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isIngesting, setIsIngesting] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [isDocsOpen, setIsDocsOpen] = useState(false);
  const { t, i18n } = useTranslation();

  const fetchDocuments = async () => {
    try {
      const res = await fetch('/api/documents', {
        headers: { 'X-API-Key': 'myAPI' }
      });
      if (res.ok) {
        const data = await res.json();
        setDocuments(data.documents || []);
      }
    } catch (err) {
      console.error("Failed to fetch documents", err);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!e.target.files || e.target.files.length === 0) return;
    setIsUploading(true);
    const file = e.target.files[0];
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await fetch('/api/documents/upload', {
        method: 'POST',
        headers: { 'X-API-Key': 'myAPI' },
        body: formData,
      });
      if (res.ok) fetchDocuments();
      else console.error("Upload failed", await res.text());
    } catch (err) {
      console.error("Failed to upload", err);
    } finally {
      setIsUploading(false);
      e.target.value = ''; // reset input
    }
  };

  const handleIngest = async () => {
    setIsIngesting(true);
    try {
      const res = await fetch('/api/documents/ingest', { 
        method: 'POST',
        headers: { 'X-API-Key': 'myAPI' }
      });
      if (!res.ok) console.error("Ingestion error", await res.text());
      fetchDocuments(); // refresh to show updated ingested status
    } catch (err) {
      console.error("Ingestion failed", err);
    } finally {
      setIsIngesting(false);
    }
  };

  const handleDelete = async (filename: string) => {
    try {
      const res = await fetch(`/api/documents/${filename}`, { 
        method: 'DELETE',
        headers: { 'X-API-Key': 'myAPI' }
      });
      if (res.ok) fetchDocuments();
    } catch (err) {
      console.error("Delete failed", err);
    }
  };

  return (
    <div className="w-80 h-full bg-surface border-r border-border flex flex-col p-4 shadow-xl z-10 text-sm">
      <h2 className="text-xl font-semibold mb-6 tracking-wide text-primary">{t('app_title', 'RAG System')}</h2>
      
      <div className="mb-4 flex items-center justify-between">
        <span className="text-textMuted uppercase text-xs font-semibold tracking-wider">Language</span>
        <select 
          value={i18n.language}
          onChange={(e) => i18n.changeLanguage(e.target.value)}
          className="bg-surface border border-border text-textMain rounded-lg p-1 text-xs focus:ring-1 focus:ring-primary outline-none"
        >
          <option value="en">English</option>
          <option value="es">Español</option>
        </select>
      </div>

      <div className="mb-6">
        <h3 className="text-textMuted uppercase text-xs font-semibold tracking-wider mb-2">Active Scenario</h3>
        <select 
          value={scenario}
          onChange={(e) => setScenario(e.target.value)}
          className="w-full bg-surface border border-border text-textMain rounded-lg p-2 focus:ring-2 focus:ring-primary outline-none"
        >
          <option value="default_client">{t('sidebar_default', 'Domain Default')}</option>
          <option value="conversational_rag">{t('sidebar_conversational', 'Conversational RAG')}</option>
          <option value="compliance_auditor">{t('sidebar_auditor', 'Compliance Auditor')}</option>
          <option value="contract_negotiator">Contract Negotiator</option>
        </select>
      </div>

      <div className="mb-6">
        <h3 className="text-textMuted uppercase text-xs font-semibold tracking-wider mb-3">Knowledge Base</h3>
        <label className={`block w-full py-3 px-4 border border-dashed border-border rounded-lg text-center cursor-pointer hover:bg-surfaceHover transition-colors ${isUploading ? 'opacity-50 pointer-events-none' : ''}`}>
          <span className="text-primary font-medium flex items-center justify-center gap-2">
            {isUploading ? (
              <><svg className="animate-spin h-4 w-4 text-primary" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none"></circle><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg> Uploading...</>
            ) : t('sidebar_upload', 'Upload Document')}
          </span>
          <input type="file" className="hidden" onChange={handleFileUpload} accept=".pdf,.txt,.md,.csv,.docx" disabled={isUploading} />
        </label>
      </div>

      <div className="flex-1 overflow-y-auto mb-4 flex flex-col">
        <button 
          onClick={() => setIsDocsOpen(!isDocsOpen)}
          className="w-full flex items-center justify-between p-3 bg-surfaceHover rounded-lg border border-border text-primary font-medium hover:bg-border transition-colors mb-2"
        >
          <span>Processed Documents & Status</span>
          <span className={`transform transition-transform ${isDocsOpen ? 'rotate-180' : ''}`}>▼</span>
        </button>

        {isDocsOpen && (
          <ul className="space-y-2 mt-2">
            {documents.map(doc => (
              <li key={doc.filename} className="p-3 bg-background rounded-lg border border-border flex flex-col gap-2 group hover:border-primaryHover transition-colors">
                <div className="flex justify-between items-start">
                  <span className="font-medium truncate w-4/5" title={doc.filename}>{doc.filename}</span>
                  <button onClick={() => handleDelete(doc.filename)} className="text-textMuted hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity">
                    ✕
                  </button>
                </div>
                <div className="flex justify-between items-center text-xs">
                  <span className="text-textMuted">
                    {doc.size > 0 ? `${(doc.size / 1024).toFixed(1)} KB` : 'Cloud'}
                  </span>
                  {(() => {
                    const s = (doc.status || '').toUpperCase();
                    if (s === 'SUCCESS' || s === 'COMPLETED') {
                      return <span className="px-2 py-0.5 bg-green-900/30 text-green-400 rounded-full border border-green-800/50 shadow-[0_0_10px_rgba(74,222,128,0.1)]">Ingested</span>;
                    }
                    if (s === 'PROCESSING') {
                      return <span className="px-2 py-0.5 bg-blue-900/30 text-blue-400 rounded-full border border-blue-800/50 animate-pulse">Processing</span>;
                    }
                    if (s === 'ERROR' || s === 'FAILED') {
                      return <span className="px-2 py-0.5 bg-red-900/30 text-red-400 rounded-full border border-red-800/50">Error</span>;
                    }
                    return <span className="px-2 py-0.5 bg-yellow-900/30 text-yellow-400 rounded-full border border-yellow-800/50">Pending</span>;
                  })()}
                </div>
              </li>
            ))}
            {documents.length === 0 && (
              <div className="text-textMuted text-center py-8">No documents in knowledge base</div>
            )}
          </ul>
        )}
      </div>

      <div className="mt-auto pt-4 border-t border-border">
        <button 
          onClick={handleIngest} 
          disabled={isIngesting || documents.length === 0}
          className={`w-full py-3 flex items-center justify-center gap-2 bg-primary text-white font-semibold rounded-lg shadow hover:bg-primaryHover disabled:opacity-50 disabled:cursor-not-allowed transition-all`}
        >
          {isIngesting ? (
            <><svg className="animate-spin h-5 w-5 text-white" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none"></circle><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg> Processing & Embedding...</>
          ) : 'Digest Documents'}
        </button>
        {isIngesting && <p className="text-xs text-textMuted text-center mt-2">This may take a few minutes...</p>}
      </div>
    </div>
  );
};
