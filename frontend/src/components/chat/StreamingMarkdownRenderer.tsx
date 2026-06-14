import React, { useMemo } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import DOMPurify from 'dompurify';

interface StreamingMarkdownProps {
  content: string;
  isStreaming: boolean;
}

/**
 * Pre-processes markdown during a stream to ensure unclosed syntax 
 * (like code blocks) doesn't break the parser or the layout.
 */
const fixIncompleteMarkdown = (markdown: string, isStreaming: boolean): string => {
  if (!isStreaming) return markdown;

  // Count the number of ``` occurrences to detect an open code block
  const codeBlockTicks = (markdown.match(/```/g) || []).length;
  
  // If odd, the code block is open. Append a closing tick so it renders properly.
  if (codeBlockTicks % 2 !== 0) {
    return markdown + '\n```';
  }
  
  return markdown;
};

const StreamingMarkdownRenderer: React.FC<StreamingMarkdownProps> = ({ content, isStreaming }) => {
  // Use useMemo to only compute the fixed markdown when content updates
  const safeContent = useMemo(() => {
    const fixed = fixIncompleteMarkdown(content, isStreaming);
    // Sanitize the text before rendering, even though react-markdown is safe, 
    // it's good practice as per original code
    return fixed;
  }, [content, isStreaming]);

  return (
    <div className="prose prose-sm dark:prose-invert max-w-none break-words">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          // Override the standard 'code' element to add basic styling
          code(props) {
            const { children, className, node, ...rest } = props;
            const match = /language-(\w+)/.exec(className || '');
            const isInline = !match && !className?.includes('language-');

            if (isInline) {
              return (
                <code className="bg-surfaceHover text-primary px-1 py-0.5 rounded text-sm font-mono" {...rest}>
                  {children}
                </code>
              );
            }
            
            return (
               <div className="bg-background rounded-md p-4 overflow-x-auto my-2 border border-border">
                 <code className={`font-mono text-sm text-textMain ${className || ''}`} {...rest}>
                   {children}
                 </code>
               </div>
            );
          }
        }}
      >
        {DOMPurify.sanitize(safeContent)}
      </ReactMarkdown>
    </div>
  );
};

export default React.memo(StreamingMarkdownRenderer);
