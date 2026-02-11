/**
 * Workflow Debug API Service - Node-level debugging and breakpoint execution
 */
import request from './request'

// Types
export interface DebugSession {
  session_id: string
  workflow_id: number
  started_at: string
  current_node?: string
  is_paused: boolean
  breakpoints: Breakpoint[]
  call_stack: CallStackFrame[]
  variables: Record<string, any>
  snapshot_count: number
}

export interface Breakpoint {
  id: string
  node_id: string
  type: 'before_node' | 'after_node' | 'on_condition' | 'on_error' | 'on_variable'
  condition?: string
  hit_count: number
  enabled: boolean
}

export interface CallStackFrame {
  node_id: string
  node_name: string
  timestamp: string
}

export interface StateSnapshot {
  timestamp: string
  node_id: string
  variables: Record<string, any>
  call_stack_depth: number
}

export interface DebugEvent {
  type: 'breakpoint_hit' | 'node_enter' | 'node_complete' | 'node_error' | 
        'error_breakpoint' | 'stopped' | 'session_state' | 'action_sent'
  node_id?: string
  node_name?: string
  breakpoint_id?: string
  variables?: Record<string, any>
  error?: string
  data?: any
}

export type DebugAction = 'continue' | 'step_into' | 'step_over' | 'step_out' | 'pause' | 'stop'

// ==================== Session Management ====================

/**
 * Create a new debug session
 */
export async function createDebugSession(workflowId: number) {
  return request({
    url: '/workflows/debug/sessions',
    method: 'post',
    data: { workflow_id: workflowId }
  })
}

/**
 * Get debug session state
 */
export async function getSessionState(sessionId: string): Promise<DebugSession> {
  return request({
    url: `/workflows/debug/sessions/${sessionId}`,
    method: 'get'
  })
}

/**
 * End debug session
 */
export async function endDebugSession(sessionId: string) {
  return request({
    url: `/workflows/debug/sessions/${sessionId}`,
    method: 'delete'
  })
}

// ==================== Breakpoint Management ====================

/**
 * Add a breakpoint
 */
export async function addBreakpoint(
  sessionId: string,
  nodeId: string,
  type: Breakpoint['type'] = 'before_node',
  condition?: string
) {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/breakpoints`,
    method: 'post',
    data: {
      node_id: nodeId,
      breakpoint_type: type,
      condition
    }
  })
}

/**
 * Remove a breakpoint
 */
export async function removeBreakpoint(sessionId: string, breakpointId: string) {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/breakpoints/${breakpointId}`,
    method: 'delete'
  })
}

/**
 * Toggle breakpoint enabled state
 */
export async function toggleBreakpoint(sessionId: string, breakpointId: string) {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/breakpoints/${breakpointId}/toggle`,
    method: 'post'
  })
}

// ==================== Debug Control ====================

/**
 * Send debug action (continue, step_into, etc.)
 */
export async function sendDebugAction(sessionId: string, action: DebugAction) {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/action`,
    method: 'post',
    data: { action }
  })
}

// ==================== Variable Inspection ====================

/**
 * Get all variables
 */
export async function getVariables(sessionId: string): Promise<{ variables: Record<string, any> }> {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/variables`,
    method: 'get'
  })
}

/**
 * Get single variable
 */
export async function getVariable(sessionId: string, variableName: string) {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/variables/${variableName}`,
    method: 'get'
  })
}

/**
 * Set variable value (during debugging)
 */
export async function setVariable(sessionId: string, variableName: string, value: any) {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/variables`,
    method: 'put',
    data: {
      variable_name: variableName,
      value
    }
  })
}

// ==================== State Snapshots ====================

/**
 * Get state snapshots
 */
export async function getSnapshots(
  sessionId: string,
  start: number = 0,
  count: number = 10
): Promise<{ snapshots: StateSnapshot[] }> {
  return request({
    url: `/workflows/debug/sessions/${sessionId}/snapshots`,
    method: 'get',
    params: { start, count }
  })
}

// ==================== WebSocket Debug Connection ====================

/**
 * Create WebSocket connection for real-time debugging
 */
export class DebugWebSocket {
  private ws: WebSocket | null = null
  private sessionId: string
  private handlers: Map<string, ((event: DebugEvent) => void)[]> = new Map()

  constructor(sessionId: string) {
    this.sessionId = sessionId
  }

  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const wsUrl = `${protocol}//${window.location.host}/api/workflows/debug/sessions/${this.sessionId}/ws`
      
      this.ws = new WebSocket(wsUrl)
      
      this.ws.onopen = () => {
        console.log(`Debug WebSocket connected for session ${this.sessionId}`)
        resolve()
      }
      
      this.ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data) as DebugEvent
          this.emit(data.type, data)
        } catch (e) {
          console.error('Failed to parse debug event:', e)
        }
      }
      
      this.ws.onerror = (error) => {
        console.error('Debug WebSocket error:', error)
        reject(error)
      }
      
      this.ws.onclose = () => {
        console.log('Debug WebSocket closed')
        this.emit('closed', { type: 'closed', data: null } as any)
      }
    })
  }

  on(eventType: string, handler: (event: DebugEvent) => void): void {
    const handlers = this.handlers.get(eventType) || []
    handlers.push(handler)
    this.handlers.set(eventType, handlers)
  }

  off(eventType: string, handler: (event: DebugEvent) => void): void {
    const handlers = this.handlers.get(eventType) || []
    const index = handlers.indexOf(handler)
    if (index > -1) {
      handlers.splice(index, 1)
    }
  }

  private emit(eventType: string, event: DebugEvent): void {
    const handlers = this.handlers.get(eventType) || []
    handlers.forEach(handler => handler(event))
    
    // Also emit to 'all' handlers
    const allHandlers = this.handlers.get('all') || []
    allHandlers.forEach(handler => handler(event))
  }

  sendAction(action: DebugAction): void {
    this.send({ command: 'action', action })
  }

  addBreakpoint(nodeId: string, type: Breakpoint['type'], condition?: string): void {
    this.send({ 
      command: 'add_breakpoint', 
      node_id: nodeId, 
      type, 
      condition 
    })
  }

  removeBreakpoint(breakpointId: string): void {
    this.send({ command: 'remove_breakpoint', breakpoint_id: breakpointId })
  }

  setVariable(name: string, value: any): void {
    this.send({ command: 'set_variable', name, value })
  }

  requestState(): void {
    this.send({ command: 'get_state' })
  }

  private send(data: any): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(data))
    } else {
      console.error('WebSocket not connected')
    }
  }

  close(): void {
    if (this.ws) {
      this.send({ command: 'close' })
      this.ws.close()
      this.ws = null
    }
  }
}
