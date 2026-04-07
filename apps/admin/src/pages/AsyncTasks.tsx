import { useEffect, useState } from "react";
import {
  Button, Modal, Popconfirm, Select, Space, Table, Tag, message,
} from "antd";
import { ReloadOutlined } from "@ant-design/icons";
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
import type { AsyncTaskRecord, ApiErrorResponse } from "../types";
import {
  listAsyncTasks,
  retryAsyncTask,
  cancelAsyncTask,
} from "../services/async-tasks";

/** 状态颜色映射 */
const STATUS_COLORS: Record<string, string> = {
  pending: "default",
  running: "processing",
  completed: "success",
  failed: "error",
  cancelled: "warning",
};
const STATUS_LABELS: Record<string, string> = {
  pending: "等待中",
  running: "执行中",
  completed: "已完成",
  failed: "失败",
  cancelled: "已取消",
};

/** 任务类型标签 */
const TYPE_LABELS: Record<string, string> = {
  timeline_generate: "时间线生成",
  file_index: "文件索引",
};

export default function AsyncTasks() {
  const [data, setData] = useState<AsyncTaskRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [statusFilter, setStatusFilter] = useState<string | undefined>();
  const [typeFilter, setTypeFilter] = useState<string | undefined>();
  const [detailTask, setDetailTask] = useState<AsyncTaskRecord | null>(null);

  const fetchTasks = () => {
    setLoading(true);
    listAsyncTasks({
      status: statusFilter,
      task_type: typeFilter,
      offset: (page - 1) * pageSize,
      limit: pageSize,
    })
      .then((res) => {
        setData(res.data.items);
        setTotal(res.data.total);
      })
      .catch(() => message.error("加载任务列表失败"))
      .finally(() => setLoading(false));
  };

  useEffect(fetchTasks, [statusFilter, typeFilter, page, pageSize]);

  const handleRetry = async (id: string) => {
    try {
      await retryAsyncTask(id);
      message.success("已重新入队");
      fetchTasks();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  const handleCancel = async (id: string) => {
    try {
      await cancelAsyncTask(id);
      message.success("已取消");
      fetchTasks();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  /** 格式化时间 */
  const fmtTime = (t: string | null) => {
    if (!t) return "—";
    return new Date(t).toLocaleString("zh-CN");
  };

  const columns: ColumnsType<AsyncTaskRecord> = [
    {
      title: "类型",
      dataIndex: "task_type",
      key: "task_type",
      width: 120,
      render: (t: string) => TYPE_LABELS[t] || t,
    },
    {
      title: "状态",
      dataIndex: "status",
      key: "status",
      width: 100,
      render: (s: string) => <Tag color={STATUS_COLORS[s]}>{STATUS_LABELS[s] || s}</Tag>,
    },
    {
      title: "重试",
      key: "retry",
      width: 80,
      render: (_, r) => `${r.retry_count}/${r.max_retries}`,
    },
    {
      title: "创建时间",
      dataIndex: "created_at",
      key: "created_at",
      width: 170,
      render: fmtTime,
    },
    {
      title: "完成时间",
      dataIndex: "completed_at",
      key: "completed_at",
      width: 170,
      render: fmtTime,
    },
    {
      title: "Worker",
      dataIndex: "locked_by",
      key: "locked_by",
      width: 120,
      render: (v: string | null) => v || "—",
    },
    {
      title: "操作",
      key: "actions",
      width: 200,
      render: (_, record) => (
        <Space>
          <Button size="small" onClick={() => setDetailTask(record)}>
            详情
          </Button>
          {(record.status === "failed" || record.status === "cancelled") && (
            <Popconfirm title="确认重试？" onConfirm={() => handleRetry(record.id)}>
              <Button size="small" type="primary">
                重试
              </Button>
            </Popconfirm>
          )}
          {(record.status === "pending" || record.status === "failed") && (
            <Popconfirm title="确认取消？" onConfirm={() => handleCancel(record.id)}>
              <Button size="small" danger>
                取消
              </Button>
            </Popconfirm>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <h2 style={{ margin: 0 }}>异步任务</h2>
        <Button icon={<ReloadOutlined />} onClick={fetchTasks}>
          刷新
        </Button>
      </div>

      <div style={{ display: "flex", gap: 12, marginBottom: 16 }}>
        <Select
          placeholder="状态筛选"
          allowClear
          style={{ width: 130 }}
          value={statusFilter}
          onChange={(v) => { setStatusFilter(v); setPage(1); }}
          options={Object.entries(STATUS_LABELS).map(([value, label]) => ({ value, label }))}
        />
        <Select
          placeholder="类型筛选"
          allowClear
          style={{ width: 150 }}
          value={typeFilter}
          onChange={(v) => { setTypeFilter(v); setPage(1); }}
          options={Object.entries(TYPE_LABELS).map(([value, label]) => ({ value, label }))}
        />
      </div>

      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{
          current: page,
          total,
          pageSize,
          showSizeChanger: true,
          pageSizeOptions: [20, 50, 100],
          onChange: (p, size) => {
            if (size !== pageSize) { setPageSize(size); setPage(1); }
            else { setPage(p); }
          },
        }}
      />

      {/* 任务详情弹窗 */}
      <Modal
        title="任务详情"
        open={!!detailTask}
        onCancel={() => setDetailTask(null)}
        footer={null}
        width={700}
      >
        {detailTask && (
          <div>
            <div style={{ display: "grid", gridTemplateColumns: "120px 1fr", gap: "8px 16px", marginBottom: 16 }}>
              <strong>任务ID:</strong> <span style={{ fontFamily: "monospace", fontSize: 12 }}>{detailTask.id}</span>
              <strong>类型:</strong> <span>{TYPE_LABELS[detailTask.task_type] || detailTask.task_type}</span>
              <strong>状态:</strong> <Tag color={STATUS_COLORS[detailTask.status]}>{STATUS_LABELS[detailTask.status] || detailTask.status}</Tag>
              <strong>重试次数:</strong> <span>{detailTask.retry_count} / {detailTask.max_retries}</span>
              <strong>优先级:</strong> <span>{detailTask.priority}</span>
              <strong>Worker:</strong> <span>{detailTask.locked_by || "—"}</span>
              <strong>创建时间:</strong> <span>{fmtTime(detailTask.created_at)}</span>
              <strong>开始时间:</strong> <span>{fmtTime(detailTask.started_at)}</span>
              <strong>完成时间:</strong> <span>{fmtTime(detailTask.completed_at)}</span>
              <strong>最早执行:</strong> <span>{fmtTime(detailTask.run_after)}</span>
            </div>

            <h4>任务参数 (payload)</h4>
            <pre style={{
              background: "#f5f5f5", padding: 12, borderRadius: 4,
              maxHeight: 200, overflow: "auto", fontSize: 12,
            }}>
              {JSON.stringify(detailTask.payload, null, 2)}
            </pre>

            {detailTask.result && (
              <>
                <h4>执行结果</h4>
                <pre style={{
                  background: "#f0f9eb", padding: 12, borderRadius: 4,
                  maxHeight: 200, overflow: "auto", fontSize: 12,
                }}>
                  {JSON.stringify(detailTask.result, null, 2)}
                </pre>
              </>
            )}

            {detailTask.error && (
              <>
                <h4>错误信息</h4>
                <pre style={{
                  background: "#fff2f0", padding: 12, borderRadius: 4,
                  maxHeight: 300, overflow: "auto", fontSize: 12, color: "#cf1322",
                }}>
                  {detailTask.error}
                </pre>
              </>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
