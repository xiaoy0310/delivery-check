export const statusType = (s) =>
  ({ pending: 'info', processing: 'warning', completed: 'success', failed: 'danger', stopped: 'info' }[s] || 'info')

export const statusLabel = (s) =>
  ({ pending: '待处理', processing: '处理中', completed: '已完成', failed: '失败', stopped: '已停止' }[s] || s)
