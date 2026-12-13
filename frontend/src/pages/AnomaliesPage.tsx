import { Link, useParams } from "react-router-dom";
import { MeasurementTable } from "../components/MeasurementTable";
import { Card, ErrorBox, Loading } from "../components/ui";
import { usePaged } from "../lib/usePaged";

export function AnomaliesPage() {
  const { shipmentId = "" } = useParams();
  const { items, hasMore, loading, error, loadMore } = usePaged("anomalies", shipmentId);
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Log anomali {shipmentId}</h1>
          <p className="muted">Pengukuran yang hasil deteksi terbarunya Anomali, menurut waktu ukur. Pengukuran yang belum dianalisis tidak muncul di sini.</p>
        </div>
        <Link className="btn btn-quiet" to={`/shipments/${shipmentId}`}>Kembali ke pengiriman</Link>
      </div>
      <ErrorBox message={error} />
      <Card title={`Anomali (${items.length}${hasMore ? "+" : ""})`}>
        <MeasurementTable items={items} />
        {loading && <Loading />}
        {hasMore && !loading && <p><button className="btn btn-quiet" onClick={loadMore}>Muat lebih banyak</button></p>}
      </Card>
    </>
  );
}
