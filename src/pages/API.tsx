import { motion } from 'framer-motion';
import { Zap, Code, Database, Key, Send } from 'lucide-react';
import Navbar from '@/components/Navbar';
import Footer from '@/components/Footer';
import BackgroundPlexus from '@/components/BackgroundPlexus';

export default function API() {
  const endpoints = [
    {
      method: 'POST',
      path: '/chat-folder',
      description: 'Query knowledge base with folder mode (uses persistent ChromaDB)',
      parameters: [
        { name: 'query', type: 'string', required: true, details: 'The text query to ask the RAG-OS agent.' },
      ],
    },
    {
      method: 'POST',
      path: '/chat-file',
      description: 'Query single file with document upload (creates temporary Vector Store)',
      parameters: [
        { name: 'file', type: 'File', required: true, details: 'The document file (.pdf, .docx, .pptx, .png, etc.) to query.' },
        { name: 'query', type: 'string', required: true, details: 'The text query based on the uploaded file.' },
      ],
    },
  ];

  return (
    <div className="min-h-screen relative flex flex-col">
      <BackgroundPlexus />
      <Navbar />

      <div className="relative z-10 max-w-7xl mx-auto flex-1 flex flex-col pt-24 pb-8 px-6">
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <div className="flex items-center gap-3 mb-2">
            <Zap className="w-8 h-8 text-primary" />
            <h1 className="text-4xl font-bold cyber-glow">API Reference</h1>
          </div>
          <p className="text-muted-foreground mb-8">
            Complete API documentation for RAG-OS integration
          </p>

          {/* API Info */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-8">
            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.1 }}
              className="p-6 rounded-xl bg-card/60 cyber-border backdrop-blur-sm"
            >
              <Database className="w-6 h-6 text-primary mb-3" />
              <div className="text-sm text-muted-foreground uppercase tracking-wider mb-1">
                Base URL
              </div>
              <div className="font-mono text-sm">http://127.0.0.1:8000</div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.2 }}
              className="p-6 rounded-xl bg-card/60 cyber-border backdrop-blur-sm"
            >
              <Key className="w-6 h-6 text-primary mb-3" />
              <div className="text-sm text-muted-foreground uppercase tracking-wider mb-1">
                Authentication
              </div>
              <div className="font-mono text-sm">Bearer Token (Header)</div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: 0.3 }}
              className="p-6 rounded-xl bg-card/60 cyber-border backdrop-blur-sm"
            >
              <Send className="w-6 h-6 text-primary mb-3" />
              <div className="text-sm text-muted-foreground uppercase tracking-wider mb-1">
                Rate Limit
              </div>
              <div className="font-mono text-sm">100 req/min (Configurable)</div>
            </motion.div>
          </div>

          {/* Endpoints */}
          <div className="space-y-6">
            {endpoints.map((endpoint, index) => (
              <motion.div
                key={endpoint.path}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.4 + index * 0.1 }}
                className="rounded-xl bg-card/60 cyber-border backdrop-blur-sm overflow-hidden"
              >
                <div className="p-6 border-b border-border/30">
                  <div className="flex items-center gap-3 mb-2">
                    <span className="px-3 py-1 rounded-lg bg-primary/20 text-primary font-mono text-sm font-bold">
                      {endpoint.method}
                    </span>
                    <span className="font-mono text-lg">{endpoint.path}</span>
                  </div>
                  <p className="text-muted-foreground">{endpoint.description}</p>
                </div>

                <div className="p-6">
                  <h4 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground mb-3">
                    Parameters
                  </h4>
                  <div className="space-y-2">
                    {endpoint.parameters.map((param) => (
                      <div
                        key={param.name}
                        className="flex items-start gap-3 p-3 rounded-lg bg-background/30"
                      >
                        <Code className="w-4 h-4 text-primary mt-1 flex-shrink-0" />
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-1">
                            <span className="font-mono font-semibold">{param.name}</span>
                            <span className="text-xs px-2 py-0.5 rounded bg-secondary/20 text-secondary">
                              {param.type}
                            </span>
                            {param.required && (
                              <span className="text-xs px-2 py-0.5 rounded bg-destructive/20 text-destructive">
                                required
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-muted-foreground mt-1">{param.details}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="p-6 bg-background/20">
                  <h4 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground mb-3">
                    Example Request
                  </h4>
                  <div className="bg-background/50 rounded-lg p-4 font-mono text-sm">
                    {endpoint.path === '/chat-folder' ? (
                        <>
                            <div className="text-primary">
                                curl -X POST http://127.0.0.1:8000/chat-folder \
                            </div>
                            <div className="text-muted-foreground pl-4">
                                -H "Content-Type: application/json" \
                            </div>
                            <div className="text-muted-foreground pl-4">
                                -d '{' "query": "What is the RAG architecture?" '}'
                            </div>
                        </>
                    ) : (
                        <>
                            <div className="text-primary">
                                curl -X POST http://127.0.0.1:8000/chat-file \
                            </div>
                            <div className="text-muted-foreground pl-4">
                                -F "file=@/path/to/my_doc.pdf" \
                            </div>
                            <div className="text-muted-foreground pl-4">
                                -F "query=Summarize this document"
                            </div>
                        </>
                    )}
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </motion.div>
      </div>

      <Footer />
    </div>
  );
}