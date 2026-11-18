# -*- coding: utf-8 -*-
"""CodeMentor 第 3 章题库（纯数据，无 import）。

20 道题：8 选择 + 4 填空 + 6 代码 + 2 分析。
代码题的输入统一为层序序列，null 表示空节点。
"""

COURSE = {
    "id": 1,
    "name": "数据结构与算法",
    "description": "计算机专业核心课：线性表、树、图、排序与查找。本作品先做第 3 章树与二叉树。",
}

CHAPTER = {
    "id": 1,
    "course_id": 1,
    "title": "第 3 章 树与二叉树",
    "order_no": 3,
    "kp_tags": ["树的基本概念", "二叉树遍历", "二叉搜索树", "完全二叉树与堆"],
}

EXERCISES = [
    {
        "id": 1,
        "type": "choice",
        "title": "树中边数与结点数的关系",
        "stem": "一棵有 10 个结点的树，共有多少条边？",
        "options": [
            "A. 8 条",
            "B. 9 条",
            "C. 10 条",
            "D. 11 条",
        ],
        "answer": "B",
        "difficulty": 1,
        "kp_tags": ["树的基本概念"],
        "source_ref": "lecture.md#3.1",
        "explanation": "一棵有 n 个结点的树恰好有 n-1 条边，10-1=9。8 条会让树断开，10 条或 11 条会产生环，都不符合树的定义。",
    },
    {
        "id": 2,
        "type": "choice",
        "title": "二叉树叶子数与度为 2 的结点数",
        "stem": "一棵二叉树中有 8 个度为 2 的结点、3 个度为 1 的结点，它的叶子结点数是多少？",
        "options": [
            "A. 7",
            "B. 8",
            "C. 9",
            "D. 11",
        ],
        "answer": "C",
        "difficulty": 1,
        "kp_tags": ["树的基本概念"],
        "source_ref": "lecture.md#3.1",
        "explanation": "由 n0=n2+1 得叶子数为 8+1=9，与度为 1 的结点数无关。此时结点总数为 8+3+9=20；7 是误用 n2-1，11 是把 n2+n1 当成了叶子数。",
    },
    {
        "id": 3,
        "type": "choice",
        "title": "满二叉树的深度",
        "stem": "一棵满二叉树共有 15 个结点，它的深度是多少？（根的深度记为 1）",
        "options": [
            "A. 3",
            "B. 4",
            "C. 5",
            "D. 8",
        ],
        "answer": "B",
        "difficulty": 1,
        "kp_tags": ["树的基本概念"],
        "source_ref": "lecture.md#3.1",
        "explanation": "深度为 k 的满二叉树有 2^k-1 个结点，2^4-1=15，所以深度为 4。3 层最多 7 个结点，5 层有 31 个，8 是把结点个数误当成了深度。",
    },
    {
        "id": 4,
        "type": "choice",
        "title": "二叉树的前序遍历",
        "stem": r"""对下面这棵二叉树进行前序遍历，结果是？

```text
          A
         / \
        B   C
       / \  /
      D   E F
```""",
        "options": [
            "A. A B D E C F",
            "B. A B D C E F",
            "C. D B E A F C",
            "D. D E B F C A",
        ],
        "answer": "A",
        "difficulty": 1,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "前序顺序是根、左、右：先访问 A，再完整处理左子树 B（B、D、E），最后处理右子树 C（C、F）。C 是左子树的中序，D 是后序，B 把右子树的 C 提前了。",
    },
    {
        "id": 5,
        "type": "choice",
        "title": "二叉树的中序遍历",
        "stem": r"""对下面这棵二叉树进行中序遍历，结果是？

```text
      1
     / \
    2   3
     \   \
      4   5
```""",
        "options": [
            "A. 2 4 1 3 5",
            "B. 4 2 1 3 5",
            "C. 1 2 4 3 5",
            "D. 2 1 4 3 5",
        ],
        "answer": "A",
        "difficulty": 1,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "中序按左、根、右访问：1 的左子树先输出 2，再输出 2 的右孩子 4；回到根 1；右子树输出 3，再输出 3 的右孩子 5，得到 2 4 1 3 5。",
    },
    {
        "id": 6,
        "type": "choice",
        "title": "二叉搜索树中序遍历的性质",
        "stem": "对一棵二叉搜索树进行中序遍历（约定结点值互不相同），得到的序列有什么特点？",
        "options": [
            "A. 严格递增",
            "B. 严格递减",
            "C. 先递增后递减",
            "D. 与插入顺序完全相同",
        ],
        "answer": "A",
        "difficulty": 1,
        "kp_tags": ["二叉搜索树"],
        "source_ref": "lecture.md#3.3",
        "explanation": "BST 满足左子树所有值小于根、右子树所有值大于根，中序按左、根、右访问，自然得到严格递增序列。递减对应“右、根、左”的逆中序；后两个选项与 BST 的有序性无关。",
    },
    {
        "id": 7,
        "type": "choice",
        "title": "二叉搜索树的查找路径",
        "stem": "依次插入 50、30、70、20、40、60、80 构造一棵二叉搜索树。查找 45 时，依次与哪些结点比较？",
        "options": [
            "A. 50, 30, 40",
            "B. 50, 30, 40, 45",
            "C. 50, 70, 60",
            "D. 50, 30, 20",
        ],
        "answer": "A",
        "difficulty": 2,
        "kp_tags": ["二叉搜索树"],
        "source_ref": "lecture.md#3.3",
        "explanation": "45<50 向左到 30，45>30 向右到 40，45>40 再向右为空，查找失败，共比较 3 个结点。45 不在树中，所以 B 多写了不存在的结点；C 在 50 处就该向左；D 在 30 处方向反了。",
    },
    {
        "id": 8,
        "type": "choice",
        "title": "完全二叉树的数组下标",
        "stem": "一棵完全二叉树按层序存放在数组 a 中，数组下标从 0 开始。下标为 5 的结点的父结点下标是多少？",
        "options": [
            "A. 1",
            "B. 2",
            "C. 3",
            "D. 4",
        ],
        "answer": "B",
        "difficulty": 2,
        "kp_tags": ["完全二叉树与堆"],
        "source_ref": "lecture.md#3.4",
        "explanation": "0 基下标下父结点为 (i-1)//2，(5-1)//2=2；反过来 2 的左孩子下标是 2*2+1=5。选 1 或 3 通常是把 1 基公式与 0 基公式混用了。",
    },
    {
        "id": 9,
        "type": "fill",
        "title": "完全二叉树的叶子数",
        "stem": "一棵完全二叉树共有 100 个结点，它的叶子结点数是多少？（只填数字）",
        "answer": "50",
        "difficulty": 2,
        "kp_tags": ["完全二叉树与堆"],
        "source_ref": "lecture.md#3.4",
        "explanation": "完全二叉树的叶子数为 ceil(n/2)，n=100 时为 50。也可推出 n 为偶数时恰有 1 个度为 1 的结点，由 n0=n2+1 与 n0+n2=99 解得 n0=50、n2=49。",
    },
    {
        "id": 10,
        "type": "fill",
        "title": "由前序和中序求后序",
        "stem": "已知一棵二叉树的前序遍历为 A B D E C F，中序遍历为 D B E A F C（结点值互不相同，序列用空格分隔）。请写出后序遍历序列，连续书写、不加空格。",
        "answer": "DEBFCA",
        "difficulty": 2,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "前序首元素 A 是根；中序中 A 左侧 D B E 为左子树，右侧 F C 为右子树。左子树根为 B，孩子为 D、E；右子树根为 C，左孩子为 F。按左、右、根输出 D E B F C A，连续写为 DEBFCA。",
    },
    {
        "id": 11,
        "type": "fill",
        "title": "二叉搜索树的高度",
        "stem": "依次插入 50、30、70、20、40、60、80 构造一棵二叉搜索树（不允许重复）。这棵树的高度是多少？约定只有一个结点的树高度为 1。",
        "answer": "3",
        "difficulty": 2,
        "kp_tags": ["二叉搜索树"],
        "source_ref": "lecture.md#3.3",
        "explanation": "50 是根，30、70 在第二层，20、40、60、80 在第三层，最长路径含 3 个结点，所以高度为 3。若按“边数”定义高度会得到 2，题目已用“单结点高度为 1”固定了约定。",
    },
    {
        "id": 12,
        "type": "fill",
        "title": "大根堆插入后的下标",
        "stem": "大根堆用数组 [95, 60, 80, 30, 50, 70, 40] 表示（下标从 0 开始）。插入 85 后，85 在数组中的下标是多少？",
        "answer": "1",
        "difficulty": 2,
        "kp_tags": ["完全二叉树与堆"],
        "source_ref": "lecture.md#3.4",
        "explanation": "85 先放在下标 7，父结点下标 3 的值是 30，85 更大，交换到下标 3；此时父结点下标 1 的值是 60，85 仍更大，再交换到下标 1；下标 0 的 95 比 85 大，停止。最终数组为 [95, 85, 80, 60, 50, 70, 40, 30]。",
    },
    {
        "id": 13,
        "type": "code",
        "title": "二叉树前序遍历",
        "stem": "读入一棵按层序给出的二叉树（空格分隔，`null` 表示空节点），输出它的前序遍历序列（空格分隔，行尾不要多余空格）。空树输出空行。",
        "starter_code": """\
import sys

class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def build_tree(tokens):
    if not tokens or tokens[0] == "null":
        return None
    root = Node(tokens[0])
    q = [root]
    i = 1
    while q and i < len(tokens):
        node = q.pop(0)
        if i < len(tokens) and tokens[i] != "null":
            node.left = Node(tokens[i])
            q.append(node.left)
        i += 1
        if i < len(tokens) and tokens[i] != "null":
            node.right = Node(tokens[i])
            q.append(node.right)
        i += 1
    return root

def solve(root):
    # TODO: 在这里实现前序遍历，返回结点值组成的列表
    return []

if __name__ == "__main__":
    tokens = sys.stdin.read().split()
    result = solve(build_tree(tokens))
    print(" ".join(map(str, result)) if isinstance(result, list) else result)
""",
        "sample_tests": [
            {"input": "1 2 3", "expected": "1 2 3"},
        ],
        "hidden_tests": [
            {"input": "null", "expected": ""},
            {"input": "7", "expected": "7"},
            {"input": "1 null 2 null 3", "expected": "1 2 3"},
            {"input": "1 2 3 4 5", "expected": "1 2 4 5 3"},
        ],
        "difficulty": 2,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "前序按“根—左—右”递归访问，层序建树后从根出发即可。空树返回空列表，输出为空行。若用栈迭代，注意先压右孩子再压左孩子。",
    },
    {
        "id": 14,
        "type": "code",
        "title": "二叉树中序遍历",
        "stem": "读入一棵按层序给出的二叉树（空格分隔，`null` 表示空节点），输出它的中序遍历序列（空格分隔，行尾不要多余空格）。空树输出空行。",
        "starter_code": """\
import sys

class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def build_tree(tokens):
    if not tokens or tokens[0] == "null":
        return None
    root = Node(tokens[0])
    q = [root]
    i = 1
    while q and i < len(tokens):
        node = q.pop(0)
        if i < len(tokens) and tokens[i] != "null":
            node.left = Node(tokens[i])
            q.append(node.left)
        i += 1
        if i < len(tokens) and tokens[i] != "null":
            node.right = Node(tokens[i])
            q.append(node.right)
        i += 1
    return root

def solve(root):
    # TODO: 在这里实现中序遍历，返回结点值组成的列表
    return []

if __name__ == "__main__":
    tokens = sys.stdin.read().split()
    result = solve(build_tree(tokens))
    print(" ".join(map(str, result)) if isinstance(result, list) else result)
""",
        "sample_tests": [
            {"input": "1 2 3", "expected": "2 1 3"},
        ],
        "hidden_tests": [
            {"input": "null", "expected": ""},
            {"input": "7", "expected": "7"},
            {"input": "1 null 2 3", "expected": "1 3 2"},
            {"input": "1 2 3 4 5", "expected": "4 2 5 1 3"},
            {"input": "5 3 8 null null 7 9", "expected": "3 5 7 8 9"},
        ],
        "difficulty": 2,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "中序按“左—根—右”递归访问；输出的是结点值序列，不是建树时的层序。空树返回空列表。递归或显式栈都能实现，注意不要漏掉右子树。",
    },
    {
        "id": 15,
        "type": "code",
        "title": "二叉树层序遍历",
        "stem": "读入一棵按层序给出的二叉树（空格分隔，`null` 表示空节点），按层从上到下、每层从左到右输出所有结点值（空格分隔，行尾不要多余空格）。空树输出空行。",
        "starter_code": """\
import sys

class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def build_tree(tokens):
    if not tokens or tokens[0] == "null":
        return None
    root = Node(tokens[0])
    q = [root]
    i = 1
    while q and i < len(tokens):
        node = q.pop(0)
        if i < len(tokens) and tokens[i] != "null":
            node.left = Node(tokens[i])
            q.append(node.left)
        i += 1
        if i < len(tokens) and tokens[i] != "null":
            node.right = Node(tokens[i])
            q.append(node.right)
        i += 1
    return root

def solve(root):
    # TODO: 在这里实现层序遍历，返回结点值组成的列表
    return []

if __name__ == "__main__":
    tokens = sys.stdin.read().split()
    result = solve(build_tree(tokens))
    print(" ".join(map(str, result)) if isinstance(result, list) else result)
""",
        "sample_tests": [
            {"input": "1 2 3", "expected": "1 2 3"},
        ],
        "hidden_tests": [
            {"input": "null", "expected": ""},
            {"input": "7", "expected": "7"},
            {"input": "1 null 2 null 3", "expected": "1 2 3"},
            {"input": "1 2 3 4 null null 5", "expected": "1 2 3 4 5"},
        ],
        "difficulty": 2,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "用队列实现 BFS：根入队，出队时访问并把非空左右孩子入队。不要用 list.pop(0)，它在头部删除是 O(n)，数据量大时会退化成 O(n^2)，应使用 deque。",
    },
    {
        "id": 16,
        "type": "code",
        "title": "二叉树的最大深度",
        "stem": "读入一棵按层序给出的二叉树（空格分隔，`null` 表示空节点），输出它的最大深度（空树为 0，只有根结点为 1）。",
        "starter_code": """\
import sys

class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def build_tree(tokens):
    if not tokens or tokens[0] == "null":
        return None
    root = Node(tokens[0])
    q = [root]
    i = 1
    while q and i < len(tokens):
        node = q.pop(0)
        if i < len(tokens) and tokens[i] != "null":
            node.left = Node(tokens[i])
            q.append(node.left)
        i += 1
        if i < len(tokens) and tokens[i] != "null":
            node.right = Node(tokens[i])
            q.append(node.right)
        i += 1
    return root

def solve(root):
    # TODO: 在这里实现，返回树的最大深度
    return 0

if __name__ == "__main__":
    tokens = sys.stdin.read().split()
    print(solve(build_tree(tokens)))
""",
        "sample_tests": [
            {"input": "1 2 3", "expected": "2"},
        ],
        "hidden_tests": [
            {"input": "null", "expected": "0"},
            {"input": "7", "expected": "1"},
            {"input": "1 null 2 null 3", "expected": "3"},
            {"input": "1 2 null 3", "expected": "3"},
            {"input": "1 2 3 4 5", "expected": "3"},
        ],
        "difficulty": 2,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "递归定义：空树深度为 0，否则为 1+max(左子树深度, 右子树深度)。单结点返回 1；也可以用层序遍历统计层数，但要先处理空树。",
    },
    {
        "id": 17,
        "type": "code",
        "title": "判断二叉搜索树是否合法",
        "stem": "读入一棵按层序给出的二叉树（空格分隔，`null` 表示空节点），判断它是否为合法二叉搜索树。约定：左子树所有值严格小于根，右子树所有值严格大于根，相等视为不合法；空树视为合法。输出 `true` 或 `false`。",
        "starter_code": """\
import sys

class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def build_tree(tokens):
    if not tokens or tokens[0] == "null":
        return None
    root = Node(tokens[0])
    q = [root]
    i = 1
    while q and i < len(tokens):
        node = q.pop(0)
        if i < len(tokens) and tokens[i] != "null":
            node.left = Node(tokens[i])
            q.append(node.left)
        i += 1
        if i < len(tokens) and tokens[i] != "null":
            node.right = Node(tokens[i])
            q.append(node.right)
        i += 1
    return root

def solve(root):
    # TODO: 在这里实现，合法返回 True，否则返回 False
    return True

if __name__ == "__main__":
    tokens = sys.stdin.read().split()
    print("true" if solve(build_tree(tokens)) else "false")
""",
        "sample_tests": [
            {"input": "2 1 3", "expected": "true"},
        ],
        "hidden_tests": [
            {"input": "null", "expected": "true"},
            {"input": "7", "expected": "true"},
            {"input": "1 null 2", "expected": "true"},
            {"input": "5 1 4 null null 3 6", "expected": "false"},
            {"input": "5 4 6 null null 3 7", "expected": "false"},
        ],
        "difficulty": 3,
        "kp_tags": ["二叉搜索树"],
        "source_ref": "lecture.md#3.3",
        "explanation": "不能只比较父子结点，必须带着祖先给出的上下界递归：左子树的上界收紧为当前值，右子树的下界收紧为当前值。空树和单结点都合法；只有右孩子的树也可能合法。",
    },
    {
        "id": 18,
        "type": "code",
        "title": "二叉树路径和",
        "stem": "第一行是目标和 target，第二行是按层序给出的二叉树（空格分隔，`null` 表示空节点）。判断是否存在一条从根到叶子的路径，使路径上所有结点值之和等于 target。输出 `true` 或 `false`；空树输出 `false`。",
        "starter_code": """\
import sys

class Node:
    def __init__(self, val):
        self.val = val
        self.left = None
        self.right = None

def build_tree(tokens):
    if not tokens or tokens[0] == "null":
        return None
    root = Node(tokens[0])
    q = [root]
    i = 1
    while q and i < len(tokens):
        node = q.pop(0)
        if i < len(tokens) and tokens[i] != "null":
            node.left = Node(tokens[i])
            q.append(node.left)
        i += 1
        if i < len(tokens) and tokens[i] != "null":
            node.right = Node(tokens[i])
            q.append(node.right)
        i += 1
    return root

def solve(root, target):
    # TODO: 在这里实现，存在从根到叶子的路径返回 True
    return False

if __name__ == "__main__":
    lines = sys.stdin.read().splitlines()
    target = int(lines[0].strip())
    tokens = lines[1].split() if len(lines) > 1 else []
    print("true" if solve(build_tree(tokens), target) else "false")
""",
        "sample_tests": [
            {"input": "4\n1 2 3", "expected": "true"},
        ],
        "hidden_tests": [
            {"input": "0\nnull", "expected": "false"},
            {"input": "7\n7", "expected": "true"},
            {"input": "1\n1 2 3", "expected": "false"},
            {"input": "-5\n-2 null -3", "expected": "true"},
            {"input": "22\n5 4 8 11 null 13 4 7 2 null null null 1", "expected": "true"},
        ],
        "difficulty": 3,
        "kp_tags": ["二叉树遍历"],
        "source_ref": "lecture.md#3.2",
        "explanation": "递归向下传递“剩余目标”：进入孩子时减去当前值，到达叶子时判断剩余值是否为 0。必须走到叶子，根结点本身不是叶子时不能提前返回；空树没有路径，直接返回 false。",
    },
    {
        "id": 19,
        "type": "analysis",
        "title": "找出 BST 校验代码的漏洞",
        "stem": r"""下面这段代码试图判断一棵二叉树是否为二叉搜索树：

```python
def is_bst(node):
    if node is None:
        return True
    if node.left and node.left.val >= node.val:
        return False
    if node.right and node.right.val <= node.val:
        return False
    return is_bst(node.left) and is_bst(node.right)
```

请完成三件事：

1. 画出一棵“这段代码返回 True、但实际不是 BST”的树，并写出它的中序遍历；
2. 说明这段代码漏掉了什么约束；
3. 给出修复思路（不必写完整代码）。""",
        "answer": r"""反例：根 10，左孩子 5，右孩子 15；15 的左孩子为 6。

```text
        10
       /  \
      5    15
          /
         6
```

局部检查都通过：5<10、10<15、6<15；但 6 位于 10 的右子树中，却小于 10，违反“右子树所有结点都大于根”。这棵树的中序是 5,10,6,15，不是递增序列。

修复：递归时携带允许区间 (low, high)，根为 (-∞, +∞)；进入左子树把上界收紧为当前值，进入右子树把下界收紧为当前值，并要求 low < val < high。也可以中序遍历并维护 prev，一旦 prev >= cur 就返回 false。""",
        "difficulty": 3,
        "kp_tags": ["二叉搜索树"],
        "source_ref": "lecture.md#3.3",
        "explanation": "评分要点：反例的树结构和局部比较条件确实都通过（30%）；指出缺的是祖先约束、6 在右子树却小于 10（40%）；给出上下界传递或中序 prev 的修复思路（30%）。只写“用中序遍历”但没说比较规则，酌情扣分。",
    },
    {
        "id": 20,
        "type": "analysis",
        "title": "两种建堆方式的复杂度",
        "stem": r"""对比两种建堆方式：

- (A) 从空堆开始，把 n 个元素逐个插入；
- (B) 先把 n 个元素放进数组，再从最后一个非叶结点开始，依次向前对每个结点执行下沉。

请回答：

1. 分别写出 (A)、(B) 的时间复杂度；
2. 说明 (B) 为什么能达到 O(n)，而不是 O(n log n)；
3. 数组下标从 0 开始时，(B) 中最后一个非叶结点的下标是多少？n=1 时如何处理？""",
        "answer": r"""(A) O(n log n)：每次插入上浮最多 O(log n)，n 次共 O(n log n)。

(B) O(n)：按高度求和，高度为 h 的结点至多 n/2^(h+1) 个，每个下沉 O(h)，总代价为 Σ n·h/2^(h+1) = O(n)。越靠近底层的结点越多，但它们能下沉的高度越小，所以不是每个结点都付 log n 的代价。

最后一个非叶结点下标为 n//2 - 1（n≥2）；n=1 时没有非叶结点，不需要下沉，建堆直接完成。必须从后往前做，只对根下沉一次不能保证整棵树成为堆。""",
        "difficulty": 3,
        "kp_tags": ["完全二叉树与堆"],
        "source_ref": "lecture.md#3.4",
        "explanation": "评分要点：两种复杂度都写对（30%）；能按高度/结点数说明求和为 O(n)，而不是只说“更快”（40%）；最后非叶下标 n//2-1 与 n=1 边界正确（30%）。写成从 1 开始下标但明确说明换算，可给分。",
    },
]
