interface PDFViewerProps {
  url: string;
}

export default function PDFViewer({ url }: PDFViewerProps) {
  return (
    <div className="flex h-full flex-col">
      <iframe
        src={url}
        title="PDF Viewer"
        className="h-full w-full rounded-lg border border-gray-200"
        style={{ minHeight: "600px" }}
      />
    </div>
  );
}
