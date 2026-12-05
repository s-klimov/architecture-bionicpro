import React, { useState } from 'react';
import { useKeycloak } from '@react-keycloak/web';

type ReportRow = {
  report_date: string;
  full_name: string;
  movements: number;
  avg_signal: number;
};

type ReportResponse = {
  message?: string;
  error?: string;
  rows?: ReportRow[];
};

const ReportPage: React.FC = () => {
  const { keycloak, initialized } = useKeycloak();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [dateFrom, setDateFrom] = useState('2026-12-01');
  const [dateTo, setDateTo] = useState('2026-12-03');

  const downloadReport = async () => {
    if (!keycloak?.token) {
      setError('Not authenticated');
      return;
    }

    const username = keycloak.tokenParsed?.preferred_username;
    if (!username) {
      setError('Not authenticated');
      return;
    }

    try {
      setLoading(true);
      setError(null);
      setReport(null);

      const params = new URLSearchParams({
        username,
        date_from: dateFrom,
        date_to: dateTo,
      });
      const response = await fetch(`${process.env.REACT_APP_API_URL}/reports?${params}`, {
        headers: {
          'Authorization': `Bearer ${keycloak.token}`
        }
      });
      const data: ReportResponse = await response.json();
      if (!response.ok) {
        setError(data.error || 'Request failed');
        return;
      }
      setReport(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred');
    } finally {
      setLoading(false);
    }
  };

  if (!initialized) {
    return <div>Loading...</div>;
  }

  if (!keycloak.authenticated) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
        <button
          onClick={() => keycloak.login()}
          className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600"
        >
          Login
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
      <div className="p-8 bg-white rounded-lg shadow-md">
        <h1 className="text-2xl font-bold mb-6">Usage Reports</h1>

        <div className="flex gap-4 mb-4">
          <label className="flex flex-col text-sm">
            From
            <input
              type="date"
              value={dateFrom}
              onChange={(event) => setDateFrom(event.target.value)}
              className="border rounded px-2 py-1"
            />
          </label>
          <label className="flex flex-col text-sm">
            To
            <input
              type="date"
              value={dateTo}
              onChange={(event) => setDateTo(event.target.value)}
              className="border rounded px-2 py-1"
            />
          </label>
        </div>

        <button
          onClick={downloadReport}
          disabled={loading}
          className={`px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 ${
            loading ? 'opacity-50 cursor-not-allowed' : ''
          }`}
        >
          {loading ? 'Generating Report...' : 'Download Report'}
        </button>

        {error && (
          <div className="mt-4 p-4 bg-red-100 text-red-700 rounded">
            {error}
          </div>
        )}

        {report && (
          <div className="mt-4 text-left">
            {report.message && <p className="mb-2">{report.message}</p>}
            <ul>
              {report.rows?.map((row) => (
                <li key={row.report_date}>
                  {row.report_date}: {row.full_name}, движений {row.movements}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
};

export default ReportPage;