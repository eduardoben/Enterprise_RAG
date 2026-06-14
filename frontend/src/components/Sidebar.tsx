import React, { useState, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import { Logo } from './Logo';
import { Plus } from '@phosphor-icons/react';
import { NewScenarioModal } from './NewScenarioModal';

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
  const [isDocsOpen, setIsDocsOpen] = useState(true);
  const [isDarkMode, setIsDarkMode] = useState(true);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [customScenarios, setCustomScenarios] = useState<{key: string, name: string}[]>([]);
  const { t, i18n } = useTranslation();

  useEffect(() => {
    setIsDarkMode(document.documentElement.classList.contains('dark'));
  }, []);

  const toggleDarkMode = () => {
    const isDark = document.documentElement.classList.toggle('dark');
    setIsDarkMode(isDark);
  };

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
      e.target.value = '';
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
      fetchDocuments();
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
    <div className="h-full w-full bg-black/5 ring-1 ring-black/5 p-1.5 rounded-[var(--radius-outer)] dark:bg-white/5 dark:ring-white/5 flex flex-col">
      <div className="flex-1 bg-surface rounded-[var(--radius-inner)] shadow-[inset_0_1px_1px_rgba(255,255,255,0.15)] p-6 flex flex-col text-base border border-border overflow-hidden">
        
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <h2 className="text-2xl font-semibold tracking-tight text-textMain flex items-center gap-2">
            <Logo className="w-6 h-6 text-primary" />
            {t('app_title', 'EnterRAG')}
          </h2>
          <div className="flex items-center gap-3">
            <button 
              onClick={toggleDarkMode}
              className="text-textMuted hover:text-textMain transition-colors outline-none flex items-center justify-center"
              title="Toggle Dark Mode"
            >
              {isDarkMode ? (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="5" />
                  <line x1="12" y1="1" x2="12" y2="3" />
                  <line x1="12" y1="21" x2="12" y2="23" />
                  <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
                  <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
                  <line x1="1" y1="12" x2="3" y2="12" />
                  <line x1="21" y1="12" x2="23" y2="12" />
                  <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
                  <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
                </svg>
              ) : (
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
            </button>
            <select 
              value={i18n.language}
              onChange={(e) => i18n.changeLanguage(e.target.value)}
              className="bg-transparent text-textMuted hover:text-textMain font-mono text-xs uppercase tracking-wider cursor-pointer outline-none transition-colors"
            >
              <option value="en">EN</option>
              <option value="es">ES</option>
            </select>
          </div>
        </div>

        {/* Scenario Select */}
        <div className="mb-8">
          <div className="flex items-center justify-between mb-3">
            <div className="text-xs uppercase tracking-[0.2em] font-medium text-textMuted">
              {t('sidebar_active_scenario', 'Active Scenario')}
            </div>
            <button 
              onClick={() => setIsModalOpen(true)}
              className="group text-[10px] uppercase tracking-[0.1em] font-medium text-textMuted hover:text-textMain px-2.5 py-1 rounded-full border border-black/5 dark:border-white/5 hover:border-black/10 dark:hover:border-white/10 bg-black/5 dark:bg-white/5 transition-colors flex items-center gap-1.5 active:scale-[0.96]"
            >
              <Plus size={12} weight="bold" className="group-hover:rotate-90 transition-transform duration-300 ease-[cubic-bezier(0.32,0.72,0,1)]" />
              {t('sidebar_new_button', 'New')}
            </button>
          </div>
          <div className="relative">
            <select 
              value={scenario}
              onChange={(e) => setScenario(e.target.value)}
              className="w-full bg-surfaceHover border border-border text-textMain rounded-xl p-3 appearance-none focus:ring-1 focus:ring-primary outline-none transition-shadow font-medium cursor-pointer text-base"
            >
              <option value="default_client">{t('sidebar_default', 'Domain Default')}</option>
              <option value="conversational_rag">{t('sidebar_conversational', 'Conversational RAG')}</option>
              <option value="compliance_auditor">{t('sidebar_auditor', 'Compliance Auditor')}</option>
              <option value="contract_negotiator">{t('sidebar_contract_negotiator', 'Contract Negotiator')}</option>
              {customScenarios.map(s => (
                <option key={s.key} value={s.key}>{s.name}</option>
              ))}
            </select>
            <div className="absolute inset-y-0 right-4 flex items-center pointer-events-none text-textMuted">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M6 9l6 6 6-6" />
              </svg>
            </div>
          </div>
        </div>

        {/* Knowledge Base */}
        <div className="mb-6 flex-shrink-0">
          <div className="text-xs uppercase tracking-[0.2em] font-medium text-textMuted mb-3">
            {t('sidebar_knowledge_base', 'Knowledge Base')}
          </div>
          <label className={`block w-full py-4 px-4 border border-dashed border-border rounded-xl text-center cursor-pointer hover:bg-surfaceHover transition-colors ${isUploading ? 'opacity-50 pointer-events-none' : ''}`}>
            <span className="text-textMain font-medium flex items-center justify-center gap-2">
              {isUploading ? (
                <><svg className="animate-spin h-4 w-4 text-textMuted" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none"></circle><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg> Uploading...</>
              ) : (
                <>
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="text-textMuted">
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                    <polyline points="17 8 12 3 7 8" />
                    <line x1="12" y1="3" x2="12" y2="15" />
                  </svg>
                  {t('sidebar_upload', 'Upload Document')}
                </>
              )}
            </span>
            <input type="file" className="hidden" onChange={handleFileUpload} accept=".pdf,.txt,.md,.csv,.docx" disabled={isUploading} />
          </label>
        </div>

        {/* Processed Documents */}
        <div className="flex-1 overflow-y-auto mb-6 pr-2">
          <button 
            onClick={() => setIsDocsOpen(!isDocsOpen)}
            className="w-full flex items-center justify-between py-2 text-textMuted hover:text-textMain transition-colors mb-2 outline-none"
          >
            <span className="text-xs uppercase tracking-[0.2em] font-medium">
              {t('sidebar_processed_docs', 'Processed Documents')}
            </span>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className={`transform transition-transform duration-[--ease-out-custom] ${isDocsOpen ? 'rotate-180' : ''}`}>
              <path d="M6 9l6 6 6-6" />
            </svg>
          </button>

          <div className={`transition-all duration-300 ease-[--ease-out-custom] overflow-hidden ${isDocsOpen ? 'opacity-100 max-h-96' : 'opacity-0 max-h-0'}`}>
            <ul className="space-y-2 mt-2 pb-2">
              {documents.map(doc => (
                <li key={doc.filename} className="p-3 bg-background/50 rounded-xl border border-border/50 flex flex-col gap-2 group hover:border-border transition-colors">
                  <div className="flex justify-between items-start">
                    <span className="flex items-center gap-2 font-mono text-sm w-4/5 text-textMain" title={doc.filename}>
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="text-primary flex-shrink-0">
                        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                        <polyline points="14 2 14 8 20 8" />
                        <line x1="16" y1="13" x2="8" y2="13" />
                        <line x1="16" y1="17" x2="8" y2="17" />
                        <polyline points="10 9 9 9 8 9" />
                      </svg>
                      <span className="truncate">{doc.filename}</span>
                    </span>
                    <button onClick={() => handleDelete(doc.filename)} className="text-textMuted hover:text-red-400 opacity-0 group-hover:opacity-100 transition-opacity">
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                        <line x1="18" y1="6" x2="6" y2="18" />
                        <line x1="6" y1="6" x2="18" y2="18" />
                      </svg>
                    </button>
                  </div>
                  <div className="flex justify-between items-center text-xs font-mono pl-6">
                    <span className="text-textMuted">
                      {doc.size > 0 ? `${(doc.size / 1024).toFixed(1)} KB` : 'Cloud'}
                    </span>
                    {(() => {
                      const s = (doc.status || '').toUpperCase();
                      if (s === 'SUCCESS' || s === 'COMPLETED') {
                        return <span className="text-emerald-400 tracking-wider">READY</span>;
                      }
                      if (s === 'PROCESSING') {
                        return <span className="text-blue-400 tracking-wider animate-pulse">PROCESSING</span>;
                      }
                      if (s === 'ERROR' || s === 'FAILED') {
                        return <span className="text-red-400 tracking-wider">ERROR</span>;
                      }
                      return <span className="text-amber-400 tracking-wider">PENDING</span>;
                    })()}
                  </div>
                </li>
              ))}
              {documents.length === 0 && (
                <div className="text-textMuted text-xs text-center py-6 italic font-serif">
                  {t('sidebar_no_docs', 'Repository is empty')}
                </div>
              )}
            </ul>
          </div>
        </div>

        {/* Footer Actions */}
        <div className="mt-auto pt-4 flex-shrink-0">
          <button 
            onClick={handleIngest} 
            disabled={isIngesting || documents.length === 0}
            className="group relative w-full py-3.5 px-4 bg-textMain text-background font-semibold rounded-full hover:bg-white active:scale-[0.97] transition-all duration-[200ms] ease-[--ease-out-custom] disabled:opacity-50 disabled:active:scale-100 flex items-center justify-between overflow-hidden text-base"
          >
            <span className="relative z-10 flex items-center gap-2">
              {isIngesting ? (
                <><svg className="animate-spin h-4 w-4" viewBox="0 0 24 24"><circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none"></circle><path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg> {t('sidebar_processing_embedding', 'Digesting...')}</>
              ) : t('sidebar_digest_docs', 'Digest Repository')}
            </span>
            {!isIngesting && (
              <span className="w-8 h-8 rounded-full bg-background/10 flex items-center justify-center transform group-hover:translate-x-1 group-active:translate-x-1 transition-transform duration-[--ease-out-custom]">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M5 12h14" />
                  <path d="M12 5l7 7-7 7" />
                </svg>
              </span>
            )}
          </button>
        </div>
      </div>
      
      <NewScenarioModal 
        isOpen={isModalOpen} 
        onClose={() => setIsModalOpen(false)}
        onSave={(scenarioKey, payload) => {
          console.log("Saving scenario:", scenarioKey, payload);
          // Assuming payload has a client_name or just using scenarioKey
          const name = payload?.client_name || scenarioKey;
          setCustomScenarios(prev => [...prev, { key: scenarioKey, name }]);
          setScenario(scenarioKey);
        }}
      />
    </div>
  );
};
