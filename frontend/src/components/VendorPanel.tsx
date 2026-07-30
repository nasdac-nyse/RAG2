import { useState } from 'react'
import { Plus, Upload, Link, FileText, Trash2 } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import type { Document, Vendor } from '@/types'

interface VendorPanelProps {
  vendors: Vendor[]
  documents: Record<number, Document[]>
  onAddVendor: (name: string) => Promise<void>
  onDeleteVendor: (vendorId: number) => Promise<void>
  onUpload: (vendorId: number, file: File) => Promise<void>
  onPaste: (vendorId: number, name: string, content: string) => Promise<void>
  onAddUrl: (vendorId: number, name: string, url: string) => Promise<void>
  onDeleteDocument: (vendorId: number, docId: number) => Promise<void>
}

export function VendorPanel({
  vendors,
  documents,
  onAddVendor,
  onDeleteVendor,
  onUpload,
  onPaste,
  onAddUrl,
  onDeleteDocument,
}: VendorPanelProps) {
  const [newVendorName, setNewVendorName] = useState('')
  const [pasteName, setPasteName] = useState('')
  const [pasteContent, setPasteContent] = useState('')
  const [urlName, setUrlName] = useState('')
  const [urlValue, setUrlValue] = useState('')
  const [activeVendor, setActiveVendor] = useState<number | null>(
    vendors.length > 0 ? vendors[0].id : null
  )

  const handleAddVendor = async () => {
    if (!newVendorName.trim()) return
    await onAddVendor(newVendorName.trim())
    setNewVendorName('')
  }

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <Input
          placeholder="Vendor name (e.g., CrowdStrike)"
          value={newVendorName}
          onChange={(e) => setNewVendorName(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleAddVendor()}
        />
        <Button onClick={handleAddVendor} disabled={!newVendorName.trim()}>
          <Plus className="mr-2 h-4 w-4" />
          Add Vendor
        </Button>
      </div>

      {vendors.length === 0 ? (
        <Card className="border-dashed">
          <CardContent className="py-8 text-center text-muted-foreground">
            Add at least 2 vendors to enable comparison
          </CardContent>
        </Card>
      ) : (
        <Tabs
          value={String(activeVendor)}
          onValueChange={(v) => setActiveVendor(Number(v))}
        >
          <TabsList className="flex-wrap h-auto">
            {vendors.map((v) => (
              <TabsTrigger key={v.id} value={String(v.id)} className="gap-2">
                {v.name}
                <span className="text-xs text-muted-foreground">
                  ({documents[v.id]?.length || 0})
                </span>
              </TabsTrigger>
            ))}
          </TabsList>

          {vendors.map((vendor) => (
            <TabsContent key={vendor.id} value={String(vendor.id)} className="space-y-4">
              <div className="flex justify-end">
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={() => onDeleteVendor(vendor.id)}
                >
                  <Trash2 className="mr-2 h-4 w-4" />
                  Remove Vendor
                </Button>
              </div>

              <div className="grid gap-4 md:grid-cols-3">
                <Card>
                  <CardHeader className="pb-3">
                    <CardTitle className="text-sm flex items-center gap-2">
                      <Upload className="h-4 w-4" />
                      Upload Files
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <label className="flex cursor-pointer flex-col items-center rounded-lg border-2 border-dashed p-6 hover:bg-muted/50">
                      <Upload className="mb-2 h-8 w-8 text-muted-foreground" />
                      <span className="text-sm text-muted-foreground">
                        PDF, DOCX, PPTX, TXT, MD, HTML
                      </span>
                      <input
                        type="file"
                        multiple
                        className="hidden"
                        accept=".pdf,.docx,.pptx,.txt,.md,.html,.htm"
                        onChange={async (e) => {
                          const files = e.target.files
                          if (files) {
                            for (const file of Array.from(files)) {
                              await onUpload(vendor.id, file)
                            }
                          }
                          e.target.value = ''
                        }}
                      />
                    </label>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-3">
                    <CardTitle className="text-sm flex items-center gap-2">
                      <Link className="h-4 w-4" />
                      Website URL
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    <Input
                      placeholder="Document name"
                      value={urlName}
                      onChange={(e) => setUrlName(e.target.value)}
                    />
                    <Input
                      placeholder="https://..."
                      value={urlValue}
                      onChange={(e) => setUrlValue(e.target.value)}
                    />
                    <Button
                      size="sm"
                      className="w-full"
                      disabled={!urlName.trim() || !urlValue.trim()}
                      onClick={async () => {
                        await onAddUrl(vendor.id, urlName.trim(), urlValue.trim())
                        setUrlName('')
                        setUrlValue('')
                      }}
                    >
                      Add URL
                    </Button>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader className="pb-3">
                    <CardTitle className="text-sm flex items-center gap-2">
                      <FileText className="h-4 w-4" />
                      Paste Text
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2">
                    <Input
                      placeholder="Document name"
                      value={pasteName}
                      onChange={(e) => setPasteName(e.target.value)}
                    />
                    <Textarea
                      placeholder="Paste website or document text..."
                      value={pasteContent}
                      onChange={(e) => setPasteContent(e.target.value)}
                      rows={3}
                    />
                    <Button
                      size="sm"
                      className="w-full"
                      disabled={!pasteName.trim() || pasteContent.length < 10}
                      onClick={async () => {
                        await onPaste(vendor.id, pasteName.trim(), pasteContent)
                        setPasteName('')
                        setPasteContent('')
                      }}
                    >
                      Add Text
                    </Button>
                  </CardContent>
                </Card>
              </div>

              {(documents[vendor.id]?.length || 0) > 0 && (
                <Card>
                  <CardHeader className="pb-3">
                    <CardTitle className="text-sm">Uploaded Documents</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-2">
                      {documents[vendor.id]?.map((doc) => (
                        <div
                          key={doc.id}
                          className="flex items-center justify-between rounded-md border p-3"
                        >
                          <div>
                            <p className="font-medium text-sm">{doc.name}</p>
                            <p className="text-xs text-muted-foreground">
                              {doc.doc_type.toUpperCase()}
                              {doc.processed && ` · ${doc.chunk_count} chunks`}
                              {doc.source_url && ` · ${doc.source_url}`}
                            </p>
                          </div>
                          <Button
                            variant="ghost"
                            size="icon"
                            onClick={() => onDeleteDocument(vendor.id, doc.id)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
            </TabsContent>
          ))}
        </Tabs>
      )}
    </div>
  )
}
