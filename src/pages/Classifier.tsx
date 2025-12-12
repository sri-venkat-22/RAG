import { useState } from 'react';
import { motion } from 'framer-motion';
import { FileText, UploadCloud, CheckCircle, XCircle, FolderOpen } from 'lucide-react';
import Navbar from '@/components/Navbar';
import Footer from '@/components/Footer';
import BackgroundPlexus from '@/components/BackgroundPlexus';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { useToast } from '@/components/ui/use-toast';
import axios from 'axios';

interface ClassificationResult {
  filename: string;
  category: string;
  status: 'Success' | 'Error';
  message: string;
}

export default function Classifier() {
  const [files, setFiles] = useState<FileList | null>(null);
  const [results, setResults] = useState<ClassificationResult[]>([]);
  const [isUploading, setIsUploading] = useState(false);
  const { toast } = useToast();

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFiles(e.target.files);
    setResults([]);
  };

  const handleUpload = async () => {
    if (!files || files.length === 0) {
      toast({ title: "No Files Selected", description: "Please select one or more documents to classify.", variant: "destructive" });
      return;
    }

    setIsUploading(true);
    setResults([]);

    // NOTE: This assumes you have created a new FastAPI endpoint called /classify-document
    const CLASSIFICATION_API_URL = 'http://127.0.0.1:8000/classify-document';

    const formData = new FormData();
    for (let i = 0; i < files.length; i++) {
      formData.append('files', files[i]);
    }

    try {
      // Assuming the FastAPI backend expects a list of files under the key 'files'
      const response = await axios.post(CLASSIFICATION_API_URL, formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      setResults(response.data.results || []);

      toast({
        title: "Classification Complete",
        description: `Successfully processed ${response.data.results.length} documents.`,
      });

    } catch (error) {
      console.error("Classification API Error:", error);
      toast({
        title: "Classification Failed",
        description: "An error occurred while communicating with the classification service.",
        variant: "destructive",
      });
    } finally {
      setIsUploading(false);
      setFiles(null);
    }
  };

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
            <FileText className="w-8 h-8 text-primary" />
            <h1 className="text-4xl font-bold cyber-glow">Document Classifier</h1>
          </div>
          <p className="text-muted-foreground mb-8">
            Automatically classify and route documents into structured knowledge folders.
          </p>

          <Card className="bg-card/60 cyber-border backdrop-blur-sm p-6">
            <CardHeader className="p-0 mb-4">
                <CardTitle className="text-xl font-semibold flex items-center gap-2">
                    <UploadCloud className="w-5 h-5 text-secondary" /> Upload Files
                </CardTitle>
            </CardHeader>
            <CardContent className="p-0">
                <div className="flex flex-col md:flex-row gap-4">
                    <input
                        type="file"
                        multiple
                        accept=".pdf,.docx,.doc"
                        onChange={handleFileChange}
                        className="flex-1 block w-full text-sm text-muted-foreground
                        file:mr-4 file:py-2 file:px-4
                        file:rounded-full file:border-0
                        file:text-sm file:font-semibold
                        file:bg-primary/20 file:text-primary
                        hover:file:bg-primary/30"
                    />
                    <Button
                        onClick={handleUpload}
                        disabled={isUploading || !files || files.length === 0}
                        className="w-full md:w-auto bg-primary hover:bg-primary/80 transition-colors"
                    >
                        {isUploading ? 'Classifying...' : 'Classify & Route'}
                    </Button>
                </div>

                {files && files.length > 0 && (
                    <p className="text-sm text-muted-foreground mt-3">
                        {files.length} file(s) selected, ready for classification.
                    </p>
                )}
            </CardContent>
          </Card>

          {/* Results Display */}
          {results.length > 0 && (
            <div className="mt-8 space-y-4">
                <h2 className="text-2xl font-bold flex items-center gap-2">
                    <FolderOpen className="w-6 h-6 text-primary" /> Classification Results
                </h2>
                {results.map((r, index) => (
                    <motion.div
                        key={index}
                        initial={{ opacity: 0, x: -10 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: index * 0.05 }}
                        className={`p-4 rounded-lg flex justify-between items-center ${
                            r.status === 'Success' ? 'bg-green-600/10 border border-green-600/30' : 'bg-destructive/10 border border-destructive/30'
                        }`}
                    >
                        <div className="flex-1">
                            <p className="font-semibold">{r.filename}</p>
                            <p className="text-sm text-muted-foreground mt-1">{r.message}</p>
                        </div>
                        <div className="text-right">
                            <span className={`px-3 py-1 text-sm font-bold rounded-full ${
                                r.status === 'Success' ? 'bg-green-600/30 text-green-400' : 'bg-destructive/30 text-destructive-foreground'
                            }`}>
                                {r.category}
                            </span>
                        </div>
                    </motion.div>
                ))}
            </div>
          )}

        </motion.div>
      </div>
      <Footer />
    </div>
  );
}