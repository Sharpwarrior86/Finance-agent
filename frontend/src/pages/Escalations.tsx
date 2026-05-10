import { useEffect, useState } from "react";
import { 
  Card, 
  CardContent, 
  CardFooter, 
  CardHeader, 
  CardTitle,
  CardDescription
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { fetchEscalated, resolveEscalation } from "@/lib/api";
import { useToast } from "@/hooks/use-toast";
import { Loader2, AlertCircle, CheckCircle2 } from "lucide-react";

interface Escalation {
  id: number;
  invoice_id: string;
  client_name: string;
  amount_due: number;
  days_overdue: number;
  contact_email: string;
  account_manager: string;
  escalation_date: string;
  resolved: boolean;
  resolution_notes?: string;
}

export function Escalations() {
  const [escalations, setEscalations] = useState<Escalation[]>([]);
  const [loading, setLoading] = useState(true);
  const [resolving, setResolving] = useState<string | null>(null);
  const { toast } = useToast();

  const loadData = async () => {
    try {
      setLoading(true);
      const data = await fetchEscalated();
      setEscalations(data);
    } catch (error) {
      toast({
        title: "Error fetching escalations",
        description: "Could not load escalation data.",
        variant: "destructive"
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [toast]);

  const handleResolve = async (invoiceId: string) => {
    try {
      setResolving(invoiceId);
      await resolveEscalation(invoiceId);
      toast({
        title: "Escalation Resolved",
        description: `Invoice ${invoiceId} has been marked as resolved.`,
      });
      loadData();
    } catch (error) {
      toast({
        title: "Failed to resolve",
        description: "An error occurred while resolving the escalation.",
        variant: "destructive"
      });
    } finally {
      setResolving(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold tracking-tight text-destructive flex items-center gap-2">
          <AlertCircle className="h-8 w-8" />
          Action Required
        </h2>
        <p className="text-muted-foreground mt-1">
          Accounts requiring human intervention (Stage 5+).
        </p>
      </div>

      {loading ? (
        <div className="flex justify-center p-8">
          <Loader2 className="h-6 w-6 animate-spin text-muted-foreground" />
        </div>
      ) : escalations.length === 0 ? (
        <Card className="bg-muted/30 border-muted border-dashed">
          <CardContent className="flex flex-col items-center justify-center p-12 text-center">
            <CheckCircle2 className="h-12 w-12 text-emerald-500 mb-4 opacity-80" />
            <p className="text-lg font-medium">All caught up!</p>
            <p className="text-sm text-muted-foreground">No open escalations require your attention right now.</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {escalations.map((item) => (
            <Card key={item.id} className="border-destructive/30 overflow-hidden relative group">
              <div className="absolute top-0 left-0 w-1 h-full bg-destructive"></div>
              <CardHeader className="pb-3">
                <div className="flex justify-between items-start">
                  <Badge variant="destructive" className="mb-2">Stage 5</Badge>
                  <span className="text-xs font-mono text-muted-foreground">{item.invoice_id}</span>
                </div>
                <CardTitle className="text-lg">{item.client_name}</CardTitle>
                <CardDescription>
                  Overdue by <span className="font-semibold text-foreground">{item.days_overdue}</span> days
                </CardDescription>
              </CardHeader>
              <CardContent className="pb-4 space-y-2 text-sm">
                <div className="flex justify-between border-b pb-2">
                  <span className="text-muted-foreground">Amount:</span>
                  <span className="font-semibold text-foreground">₹{item.amount_due.toLocaleString()}</span>
                </div>
                <div className="flex justify-between border-b pb-2">
                  <span className="text-muted-foreground">Contact:</span>
                  <span className="text-foreground truncate max-w-[150px]" title={item.contact_email}>
                    {item.contact_email}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Manager:</span>
                  <span className="text-foreground">{item.account_manager || "Unassigned"}</span>
                </div>
              </CardContent>
              <CardFooter className="bg-muted/30 border-t pt-4">
                <Button 
                  variant="outline" 
                  className="w-full border-destructive/30 hover:bg-destructive/10 text-destructive"
                  onClick={() => handleResolve(item.invoice_id)}
                  disabled={resolving === item.invoice_id}
                >
                  {resolving === item.invoice_id ? (
                    <><Loader2 className="h-4 w-4 mr-2 animate-spin" /> Resolving...</>
                  ) : (
                    <><CheckCircle2 className="h-4 w-4 mr-2" /> Mark Resolved</>
                  )}
                </Button>
              </CardFooter>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
