import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { useUserStore } from './user'

export interface MenuItem {
  key: string
  label: string
  icon: string
  route: string
  expandable?: boolean
  children?: MenuItem[]
  requires_admin?: boolean
}

export const useMenuStore = defineStore('menu', () => {
  // State
  const userStore = useUserStore()
  
  // Getters
  const upperNavItems = computed(() => {
    const items: MenuItem[] = [
      {
        key: 'chat',
        label: '智能问答',
        icon: 'ChatDotRound',
        route: '/chat'
      },
      {
        key: 'smart-query',
        label: '智能问数',
        icon: 'DataAnalysis',
        route: '/smart-query'
      },
      {
        key: 'creation',
        label: '智能创作',
        icon: 'EditPen',
        route: '/creation'
      },
      {
        key: 'market',
        label: '智能体市场',
        icon: 'Shop',
        route: '/market'
      }
    ]
    
    return items
  })
  
  const lowerNavItems = computed(() => {
    const items: MenuItem[] = [
      {
        key: 'knowledge',
        label: '知识库',
        icon: 'Collection',
        route: '/knowledge'
      },
      {
        key: 'workflow',
        label: '工作流编排',
        icon: 'Connection',
        route: '/workflow',
        expandable: true,
        children: [
          {
            key: 'workflow-list',
            label: '工作流列表',
            icon: 'List',
            route: '/workflow/list'
          },
          // 可视化编排已移除
        ]
      },
      {
        key: 'agent',
        label: '智能体管理',
        icon: 'Cpu',
        route: '/agent',
        expandable: true,
        children: [
          {
            key: 'agent-basic',
            label: '基础管理',
            icon: 'Setting',
            route: '/agent'
          },
          {
            key: 'agent-enhanced',
            label: '编排平台',
            icon: 'Platform',
            route: '/agent-enhanced'
          }
        ]
      },
      {
        key: 'plugins',
        label: '插件管理',
        icon: 'Opportunity',
        route: '/plugins',
        expandable: true,
        children: [
          {
            key: 'plugins-list',
            label: '插件列表',
            icon: 'List',
            route: '/plugins'
          },
          {
            key: 'plugin-builder',
            label: '插件构建',
            icon: 'Edit',
            route: '/plugin-builder'
          },
          {
            key: 'mcp-market',
            label: 'MCP工具市场',
            icon: 'Shop',
            route: '/mcp-market'
          }
        ]
      },
      {
        key: 'prompts',
        label: '提示词管理',
        icon: 'Document',
        route: '/prompts'
      },
      {
        key: 'templates',
        label: '模板中心',
        icon: 'Files',
        route: '/templates'
      },
      {
        key: 'evaluation',
        label: '评测中心',
        icon: 'DataLine',
        route: '/evaluation'
      }
    ]
    
    // 如果是超级管理员，添加系统管理菜单
    if (userStore.user?.is_superuser) {
      items.push({
        key: 'system',
        label: '系统管理',
        icon: 'Setting',
        route: '/system',
        expandable: true,
        children: [
          {
            key: 'users',
            label: '用户管理',
            icon: 'User',
            route: '/system/users'
          },
          {
            key: 'roles',
            label: '角色管理',
            icon: 'UserFilled',
            route: '/system/roles'
          },
          {
            key: 'llm-configs',
            label: '大模型管理',
            icon: 'Cpu',
            route: '/system/llm-configs'
          }
        ],
        requires_admin: true
      })
    }
    
    return items
  })
  
  return {
    // Getters
    upperNavItems,
    lowerNavItems
  }
})