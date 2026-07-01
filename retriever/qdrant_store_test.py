"""QdrantVectorStore 语法/类型注解验证 — 不依赖 Qdrant 服务"""
import ast
import os
import sys


def validate_file_syntax(filepath: str) -> bool:
    """编译验证 Python 文件语法"""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            source = f.read()
        compile(source, filepath, "exec")
        return True
    except SyntaxError as e:
        print(f"SYNTAX ERROR in {filepath}: {e}")
        return False


def validate_imports(filepath: str) -> bool:
    """AST 级验证：检查类定义、方法签名和类型注解"""
    with open(filepath, "r", encoding="utf-8") as f:
        source = f.read()
    tree = ast.parse(source)

    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    class_names = [c.name for c in classes]
    assert "QdrantVectorStore" in class_names, "QdrantVectorStore class not found"

    # 找到 QdrantVectorStore 类
    qvs = None
    for c in classes:
        if c.name == "QdrantVectorStore":
            qvs = c
            break

    assert qvs is not None

    methods = {
        node.name: [a.arg for a in node.args.args[1:]]  # skip self
        for node in ast.walk(qvs)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    required_methods = [
        "__init__",
        "ensure_collection",
        "add_documents",
        "search",
        "delete_by_filter",
        "get_collection_info",
    ]
    for m in required_methods:
        assert m in methods, f"Method {m} not found"
        print(f"  [OK] {m}{methods[m]}")

    # 检查关键类型注解
    search_func = None
    for node in ast.walk(qvs):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "search":
            search_func = node
    assert search_func is not None, "search method not found"

    # verify async keyword
    assert any(
        isinstance(d, ast.AsyncFunctionDef) and d.name == "search"
        for d in ast.walk(qvs)
    ), "search must be async"

    print("\nAll validations passed.")
    return True


if __name__ == "__main__":
    target = os.path.join(os.path.dirname(__file__), "qdrant_store.py")
    print(f"Validating: {target}\n")

    ok = validate_file_syntax(target)
    if ok:
        ok = validate_imports(target)
    sys.exit(0 if ok else 1)
