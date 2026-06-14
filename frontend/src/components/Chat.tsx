import React, { useState, useRef, useEffect } from 'react';
import { useTranslation } from 'react-i18next';
import StreamingMarkdownRenderer from './chat/StreamingMarkdownRenderer';
import { Logo } from './Logo';

type Message = {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
};

interface ChatProps {
  scenario: string;
}

export const Chat: React.FC<ChatProps> = ({ scenario }) => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const { t, i18n } = useTranslation();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim()) return;
    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input.trim() };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsLoading(true);

    const systemMsgId = 'sys-' + Date.now().toString();
    setMessages(prev => [...prev, { id: systemMsgId, role: 'system', content: t('processing', 'Processing...') }]);

    try {
      const response = await fetch('/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-API-Key': 'myAPI'
        },
        body: JSON.stringify({ message: userMsg.content, scenario, language: i18n.language })
      });

      if (!response.ok) {
        throw new Error(`Error: ${response.statusText}`);
      }

      if (!response.body) throw new Error("No response body");
      const reader = response.body.getReader();
      const decoder = new TextDecoder("utf-8");
      let done = false;

      while (!done) {
        const { value, done: doneReading } = await reader.read();
        done = doneReading;
        if (value) {
          const chunk = decoder.decode(value);
          const lines = chunk.split('\n');
          for (let line of lines) {
            if (line.startsWith('data: ')) {
              try {
                const dataStr = line.substring(6);
                if (dataStr.trim() === '') continue;
                const data = JSON.parse(dataStr);
                
                if (data.event === 'status') {
                  setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: data.data } : m));
                } else if (data.event === 'draft') {
                  setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: t('drafting_complete', 'Drafting complete...') } : m));
                } else if (data.event === 'final') {
                  setMessages(prev => prev.filter(m => m.id !== systemMsgId));
                  setMessages(prev => [...prev, { id: Date.now().toString(), role: 'assistant', content: data.data }]);
                } else if (data.event === 'error') {
                  setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Error: ${data.data}` } : m));
                }
              } catch (e) {
                console.error('Error parsing SSE data', e, line);
              }
            }
          }
        }
      }
    } catch (error: any) {
      setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Error: ${error.message}` } : m));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full bg-background relative pt-4 md:pt-0">
      
      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto px-4 md:px-8 space-y-6 pb-8 scroll-smooth">
        {messages.map((msg) => (
          <div 
            key={msg.id} 
            className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'} animate-[fadeInUp_0.5s_cubic-bezier(0.23,1,0.32,1)_forwards] opacity-0 translate-y-3 gap-3`}
            style={{ animationFillMode: 'forwards' }}
          >
            {msg.role === 'assistant' && (
              <div className="w-8 h-8 rounded-full bg-surface flex flex-shrink-0 items-center justify-center shadow-sm border border-border mt-2">
                <Logo className="w-4 h-4 text-primary" />
              </div>
            )}
            <div className={`max-w-3xl rounded-3xl px-6 py-4
              ${msg.role === 'user' ? 'bg-textMain text-background rounded-br-md shadow-[0_4px_14px_rgba(0,0,0,0.05)]' : 
                msg.role === 'assistant' ? 'bg-surface text-textMain rounded-bl-md shadow-[inset_0_1px_1px_rgba(255,255,255,0.1),_0_2px_10px_rgba(0,0,0,0.02)] border border-border/50 prose prose-base dark:prose-invert max-w-none' : 
                'bg-transparent text-textMuted italic text-base text-center w-full shadow-none font-serif'}
            `}>
              {msg.role === 'assistant' ? (
                <StreamingMarkdownRenderer 
                  content={msg.content} 
                  isStreaming={msg.id.startsWith('sys-')} 
                />
              ) : (
                <pre className="whitespace-pre-wrap font-sans text-base leading-relaxed">{msg.content}</pre>
              )}
            </div>
          </div>
        ))}

        {/* Empty State */}
        {messages.length === 0 && (
          <div className="h-full flex flex-col items-center justify-center text-textMuted animate-[fadeInUp_0.6s_cubic-bezier(0.23,1,0.32,1)_forwards]">
            <div className="w-20 h-20 mb-8 rounded-full bg-surface flex items-center justify-center shadow-[inset_0_1px_1px_rgba(255,255,255,0.1),_0_4px_20px_rgba(0,0,0,0.03)] border border-border/50">
              <Logo className="w-10 h-10 text-primary" />
            </div>
            <h3 className="text-3xl font-semibold text-textMain tracking-tight mb-3">
              {t('how_can_i_help', 'How can I assist you?')}
            </h3>
            {scenario === 'compliance_auditor' ? (
              <p className="text-base text-center max-w-md leading-relaxed font-serif text-textMuted/80">
                {t('upload_audit_doc', 'Upload a document or paste text below to conduct a policy audit.')}
              </p>
            ) : (
              <p className="text-base text-center max-w-md leading-relaxed font-serif text-textMuted/80">
                {t('ask_about_docs', 'Ask a question based on the synthesized knowledge repository.')}
              </p>
            )}
          </div>
        )}
        <div ref={messagesEndRef} className="h-4" />
      </div>

      {/* Input Area (Double-Bezel) */}
      <div className="p-4 md:px-8 pb-8 bg-background relative z-20">
        <div className="max-w-4xl mx-auto">
          {/* Outer Shell */}
          <div className="bg-black/5 ring-1 ring-black/5 dark:bg-white/5 dark:ring-white/5 p-1.5 rounded-[var(--radius-outer)] shadow-2xl flex">
            {/* Inner Core */}
            <div className="flex-1 bg-surface rounded-[var(--radius-inner)] shadow-[inset_0_1px_1px_rgba(255,255,255,0.15)] border border-border flex items-center pr-1.5 pl-2 relative">
              
              {scenario === 'compliance_auditor' && (
                <label className="flex items-center justify-center p-3 cursor-pointer group shrink-0" title="Upload Document">
                  <div className="w-8 h-8 rounded-full bg-background/50 border border-border/50 flex items-center justify-center group-hover:bg-background group-hover:border-border transition-colors">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" className="text-textMuted group-hover:text-primary transition-colors">
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                      <polyline points="17 8 12 3 7 8" />
                      <line x1="12" y1="3" x2="12" y2="15" />
                    </svg>
                  </div>
                  <input 
                    type="file" 
                    className="hidden" 
                    disabled={isLoading}
                    accept=".pdf,.txt,.md,.csv,.docx"
                    onChange={async (e) => {
                      if (!e.target.files || e.target.files.length === 0) return;
                      const file = e.target.files[0];
                      const formData = new FormData();
                      formData.append('file', file);
                      
                      setIsLoading(true);
                      const systemMsgId = 'sys-' + Date.now().toString();
                      setMessages(prev => [...prev, { id: systemMsgId, role: 'system', content: t('parsing_document', 'Parsing {{filename}} for audit...', { filename: file.name }) }]);
                      
                      try {
                        const res = await fetch('/api/parse_document', {
                          method: 'POST',
                          headers: { 'X-API-Key': 'myAPI' },
                          body: formData,
                        });
                        if (res.ok) {
                          const data = await res.json();
                          setMessages(prev => prev.filter(m => m.id !== systemMsgId));
                          setInput(`Please audit the following document named ${file.name}:\n\n${data.text}`);
                        } else {
                          setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Parsing Error: ${res.statusText}` } : m));
                        }
                      } catch (err: any) {
                        setMessages(prev => prev.map(m => m.id === systemMsgId ? { ...m, content: `Error: ${err.message}` } : m));
                      } finally {
                        setIsLoading(false);
                        e.target.value = '';
                      }
                    }} 
                  />
                </label>
              )}

              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSend()}
                placeholder={t('input_placeholder', 'Type your query...')}
                disabled={isLoading}
                className="flex-1 bg-transparent border-none px-4 py-4 text-textMain placeholder:text-textMuted/50 focus:outline-none disabled:opacity-50 font-medium text-base"
              />
              
              <button
                onClick={handleSend}
                disabled={isLoading || !input.trim()}
                className="group w-10 h-10 rounded-full bg-textMain text-background flex items-center justify-center hover:bg-white active:scale-[0.97] transition-all duration-[--ease-out-custom] disabled:opacity-30 disabled:active:scale-100 flex-shrink-0 ml-2"
              >
                <span className="transform group-hover:-translate-y-0.5 group-active:-translate-y-0.5 transition-transform duration-[--ease-out-custom]">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="12" y1="19" x2="12" y2="5" />
                    <polyline points="5 12 12 5 19 12" />
                  </svg>
                </span>
              </button>
            </div>
          </div>
        </div>
      </div>
      
      {/* Need to add global keyframes since Tailwind doesn't have an inline equivalent easily */}
      <style>{`
        @keyframes fadeInUp {
          from {
            opacity: 0;
            transform: translateY(12px) scale(0.98);
          }
          to {
            opacity: 1;
            transform: translateY(0) scale(1);
          }
        }
      `}</style>
    </div>
  );
};
