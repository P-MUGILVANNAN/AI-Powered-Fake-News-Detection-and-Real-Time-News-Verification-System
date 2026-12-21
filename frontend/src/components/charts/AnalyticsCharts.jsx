import React from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  LineChart,
  Line,
  PieChart,
  Pie,
  Cell,
  Legend,
} from 'recharts';

const CHART_COLORS = ['#2563EB', '#4F46E5', '#D97706', '#DC2626', '#0F172A', '#64748B'];

export function SimpleBarChart({ data = [], dataKey = 'count', nameKey = 'name', height = 240 }) {
  if (!data.length) {
    return <p className="text-sm text-textSecondary py-12 text-center">No chart data yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
        <XAxis dataKey={nameKey} tick={{ fontSize: 12, fill: '#64748B' }} />
        <YAxis tick={{ fontSize: 12, fill: '#64748B' }} allowDecimals={false} />
        <Tooltip />
        <Bar dataKey={dataKey} fill="#2563EB" radius={[4, 4, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function SimpleLineChart({ data = [], dataKey = 'count', nameKey = 'date', height = 240 }) {
  if (!data.length) {
    return <p className="text-sm text-textSecondary py-12 text-center">No trend data yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
        <XAxis dataKey={nameKey} tick={{ fontSize: 11, fill: '#64748B' }} />
        <YAxis tick={{ fontSize: 12, fill: '#64748B' }} allowDecimals={false} />
        <Tooltip />
        <Line type="monotone" dataKey={dataKey} stroke="#4F46E5" strokeWidth={2} dot={{ r: 3 }} />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function SimplePieChart({ data = [], dataKey = 'count', nameKey = 'name', height = 240 }) {
  if (!data.length) {
    return <p className="text-sm text-textSecondary py-12 text-center">No distribution data yet.</p>;
  }
  return (
    <ResponsiveContainer width="100%" height={height}>
      <PieChart>
        <Pie
          data={data}
          dataKey={dataKey}
          nameKey={nameKey}
          cx="50%"
          cy="50%"
          innerRadius={45}
          outerRadius={78}
          paddingAngle={2}
        >
          {data.map((_, idx) => (
            <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
          ))}
        </Pie>
        <Tooltip />
        <Legend wrapperStyle={{ fontSize: 12 }} />
      </PieChart>
    </ResponsiveContainer>
  );
}
