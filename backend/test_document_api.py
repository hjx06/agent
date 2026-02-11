"""
API测试脚本 - 验证文档处理功能
================================

使用说明：
1. 确保后端服务已启动（python main.py）
2. 运行此脚本：python test_document_api.py
3. 或手动测试以下API端点

"""

import requests
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

# 配置
BASE_URL = "http://127.0.0.1:8000/api"
KB_ID = 1  # 使用现有知识库ID，或修改为实际ID

def test_list_knowledge_bases():
    """列出所有知识库"""
    print("\n[1] 获取知识库列表")
    print("-" * 50)
    
    try:
        response = requests.get(f"{BASE_URL}/knowledge-bases")
        if response.status_code == 200:
            kbs = response.json()
            if kbs:
                print(f"✓ 找到 {len(kbs)} 个知识库")
                for kb in kbs[:3]:
                    print(f"  - {kb['name']} (ID: {kb['id']}, 文档数: {kb.get('document_count', 0)})")
                return kbs[0]['id'] if kbs else None
            else:
                print("✗ 没有知识库")
                return None
        else:
            print(f"✗ 错误 {response.status_code}: {response.text}")
            return None
    except Exception as e:
        print(f"✗ 请求失败: {e}")
        return None

def test_list_documents(kb_id):
    """列出知识库中的文档"""
    print(f"\n[2] 获取知识库 {kb_id} 中的文档")
    print("-" * 50)
    
    try:
        response = requests.get(f"{BASE_URL}/knowledge-bases/{kb_id}/documents")
        if response.status_code == 200:
            data = response.json()
            docs = data.get('documents', [])
            print(f"✓ 获取 {len(docs)} 个文档")
            
            for doc in docs[:5]:
                status = "✓ 已处理" if doc['is_processed'] else "⏳ 未处理"
                chunks = doc.get('chunk_count', 0)
                print(f"  - {doc['filename']} (ID: {doc['id']}) {status} - {chunks}个块")
            
            return docs
        else:
            print(f"✗ 错误 {response.status_code}")
            return []
    except Exception as e:
        print(f"✗ 请求失败: {e}")
        return []

def test_get_document_status(kb_id, doc_id):
    """获取文档处理状态"""
    print(f"\n[3] 获取文档 {doc_id} 的处理状态")
    print("-" * 50)
    
    try:
        response = requests.get(f"{BASE_URL}/knowledge-bases/{kb_id}/documents/{doc_id}/status")
        if response.status_code == 200:
            status = response.json()
            print(f"✓ 文档状态:")
            print(f"  - 状态: {status.get('status', 'unknown')}")
            print(f"  - 进度: {status.get('progress', 0)}%")
            print(f"  - 创建块数: {status.get('chunks_created', 0)}")
            if status.get('error_message'):
                print(f"  - 错误: {status['error_message']}")
            return status
        else:
            print(f"✗ 错误 {response.status_code}")
            return None
    except Exception as e:
        print(f"✗ 请求失败: {e}")
        return None

def test_get_document_chunks(kb_id, doc_id):
    """获取文档的分块"""
    print(f"\n[4] 获取文档 {doc_id} 的分块")
    print("-" * 50)
    
    try:
        response = requests.get(f"{BASE_URL}/knowledge-bases/{kb_id}/documents/{doc_id}/chunks")
        if response.status_code == 200:
            data = response.json()
            chunks = data.get('chunks', [])
            print(f"✓ 获取 {len(chunks)} 个分块")
            
            for chunk in chunks[:3]:
                content_preview = chunk['content'][:60].replace('\n', ' ')
                print(f"  - 块 {chunk.get('chunk_index', '?')}: {content_preview}...")
            
            return chunks
        else:
            print(f"✗ 错误 {response.status_code}")
            return []
    except Exception as e:
        print(f"✗ 请求失败: {e}")
        return []

def test_upload_and_process_document(kb_id):
    """上传并处理文档"""
    print(f"\n[5] 上传并处理文档到知识库 {kb_id}")
    print("-" * 50)
    
    with TemporaryDirectory() as temp_dir:
        # 创建测试文件
        test_file = os.path.join(temp_dir, "api_test.txt")
        with open(test_file, 'w', encoding='utf-8') as f:
            f.write("""API测试文档

这是通过API上传的测试文档。

包含多个段落来测试分块功能。

第一个测试段落内容。
第二个测试段落内容。
第三个测试段落内容。
""")
        
        try:
            # 上传文档
            print("上传文件...")
            with open(test_file, 'rb') as f:
                files = {'file': ('api_test.txt', f, 'text/plain')}
                data = {'process_immediately': 'true'}
                response = requests.post(
                    f"{BASE_URL}/knowledge-bases/{kb_id}/documents",
                    files=files,
                    data=data
                )
            
            if response.status_code == 200:
                doc = response.json()
                doc_id = doc['id']
                print(f"✓ 文档上传成功 (ID: {doc_id})")
                print(f"  - 文件名: {doc['filename']}")
                print(f"  - 已处理: {doc.get('is_processed', False)}")
                print(f"  - 块数: {doc.get('chunk_count', 0)}")
                
                # 获取最新状态
                import time
                time.sleep(1)
                return test_get_document_status(kb_id, doc_id)
            else:
                print(f"✗ 上传失败 {response.status_code}: {response.text}")
                return None
        except Exception as e:
            print(f"✗ 请求失败: {e}")
            return None

def main():
    print("\n" + "="*60)
    print("文档处理API测试")
    print("="*60)
    
    # 获取知识库
    kb_id = test_list_knowledge_bases()
    if not kb_id:
        print("\n✗ 无法获取知识库，请检查后端是否运行")
        print(f"  后端应该运行在: {BASE_URL}")
        return
    
    # 列出文档
    docs = test_list_documents(kb_id)
    
    # 测试现有文档
    if docs:
        doc = docs[0]
        test_get_document_status(kb_id, doc['id'])
        test_get_document_chunks(kb_id, doc['id'])
    
    # 上传新文档
    test_upload_and_process_document(kb_id)
    
    print("\n" + "="*60)
    print("测试完成")
    print("="*60)
    print("\n提示:")
    print("- 检查所有文档的状态是否都被正确设置")
    print("- 验证分块数量是否大于0")
    print("- 查看是否有任何错误信息")
    print("- 对PDF和DOCX文件重复这个测试")

if __name__ == "__main__":
    main()
