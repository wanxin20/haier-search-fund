import { useEffect, useState } from "react";
import { Table, Tag, Select, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import api from "../services/api";

interface ProjectRecord {
  id: string;
  name: string;
  description: string | null;
  workspace_id: string;
  owner_id: string | null;
  stage: string;
  priority: string;
  created_at: string | null;
}

const STAGE_LABELS: Record<string, string> = {
  research: "立项调研", screening: "初筛通过", due_diligence: "深度尽调",
  investment_review: "投决会审", signing: "签约交割", post_investment: "投后管理",
};

const STAGE_COLORS: Record<string, string> = {
  research: "blue", screening: "green", due_diligence: "orange",
  investment_review: "purple", signing: "magenta", post_investment: "cyan",
};

const STAGE_OPTIONS = Object.entries(STAGE_LABELS).map(([value, label]) => ({ value, label }));

export default function Projects() {
  const [data, setData] = useState<ProjectRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);

  const fetchProjects = (p = page) => {
    setLoading(true);
    api.get("/projects", { params: { offset: (p - 1) * 20, limit: 20 } })
      .then((res) => { setData(res.data.items); setTotal(res.data.total); })
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchProjects(); }, [page]);

  const changeStage = async (id: string, stage: string) => {
    try {
      await api.put(`/projects/${id}/stage`, { stage });
      message.success("阶段已更新");
      fetchProjects();
    } catch (err: any) {
      message.error(err.response?.data?.message || "阶段更新失败");
    }
  };

  const columns: ColumnsType<ProjectRecord> = [
    { title: "项目名称", dataIndex: "name", key: "name" },
    { title: "描述", dataIndex: "description", key: "description", ellipsis: true },
    {
      title: "阶段", dataIndex: "stage", key: "stage",
      render: (stage: string, record) => (
        <Select
          value={stage}
          size="small"
          style={{ width: 130 }}
          options={STAGE_OPTIONS}
          onChange={(v) => changeStage(record.id, v)}
          optionRender={(option) => (
            <Tag color={STAGE_COLORS[option.value as string]}>{option.label}</Tag>
          )}
        />
      ),
    },
    {
      title: "优先级", dataIndex: "priority", key: "priority",
      render: (p: string) => {
        const colors: Record<string, string> = { low: "default", medium: "blue", high: "orange", urgent: "red" };
        const labels: Record<string, string> = { low: "低", medium: "中", high: "高", urgent: "紧急" };
        return <Tag color={colors[p]}>{labels[p] || p}</Tag>;
      },
    },
    {
      title: "创建时间", dataIndex: "created_at", key: "created_at",
      render: (v: string) => v ? new Date(v).toLocaleString("zh-CN") : "-",
    },
  ];

  return (
    <div>
      <h2 style={{ marginBottom: 16 }}>项目管理</h2>
      <Table
        columns={columns} dataSource={data} rowKey="id" loading={loading}
        pagination={{ current: page, total, pageSize: 20, onChange: setPage }}
      />
    </div>
  );
}
