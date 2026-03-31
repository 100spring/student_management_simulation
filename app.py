"""
Backend: Quản lý Sinh viên với B-Tree Index
Flask REST API — chạy: python app.py
Sau đó mở trình duyệt tại: http://localhost:5000
"""

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import time, os

app = Flask(__name__, static_folder='.')
CORS(app)

# B-TREE (bậc 3: t=2, tối đa 2 keys, tối đa 3 con)
class BTreeNode:
    def __init__(self, leaf=True):
        self.keys = [] # list of {'k': key, 'v': value}
        self.children = []
        self.leaf = leaf

    def to_dict(self):
        return {
            'keys': self.keys,
            'leaf': self.leaf,
            'children': [c.to_dict() for c in self.children]
        }


class BTree:
    def __init__(self):
        self.t = 2
        self.root = BTreeNode(leaf=True)

    def search(self, key, node=None):
        if node is None:
            node = self.root
        i = 0
        while i < len(node.keys) and key > node.keys[i]['k']:
            i += 1
        if i < len(node.keys) and key == node.keys[i]['k']:
            return {'node': node, 'index': i}
        if node.leaf:
            return None
        return self.search(key, node.children[i])

    def insert(self, key, val):
        root = self.root
        if len(root.keys) == 2 * self.t - 1:
            new_root = BTreeNode(leaf=False)
            new_root.children.append(self.root)
            self._split_child(new_root, 0)
            self.root = new_root
        self._insert_non_full(self.root, key, val)

    def _insert_non_full(self, node, key, val):
        i = len(node.keys) - 1
        if node.leaf:
            node.keys.append(None)
            while i >= 0 and key < node.keys[i]['k']:
                node.keys[i + 1] = node.keys[i]
                i -= 1
            node.keys[i + 1] = {'k': key, 'v': val}
        else:
            while i >= 0 and key < node.keys[i]['k']:
                i -= 1
            i += 1
            if len(node.children[i].keys) == 2 * self.t - 1:
                self._split_child(node, i)
                if key > node.keys[i]['k']:
                    i += 1
            self._insert_non_full(node.children[i], key, val)

    def _split_child(self, parent, i):
        t = self.t
        child = parent.children[i]
        new_node = BTreeNode(leaf=child.leaf)
        mid = t - 1
        parent.keys.insert(i, child.keys[mid])
        parent.children.insert(i + 1, new_node)
        new_node.keys = child.keys[mid + 1:]
        child.keys = child.keys[:mid]
        if not child.leaf:
            new_node.children = child.children[t:]
            child.children = child.children[:t]

    def delete(self, key):
        self._delete(self.root, key)
        if len(self.root.keys) == 0 and not self.root.leaf:
            self.root = self.root.children[0]

    def _delete(self, node, key):
        t = self.t
        i = 0
        while i < len(node.keys) and key > node.keys[i]['k']:
            i += 1
        if i < len(node.keys) and node.keys[i]['k'] == key:
            if node.leaf:
                node.keys.pop(i)
            else:
                if len(node.children[i].keys) >= t:
                    pred = self._get_pred(node.children[i])
                    node.keys[i] = pred
                    self._delete(node.children[i], pred['k'])
                elif len(node.children[i + 1].keys) >= t:
                    succ = self._get_succ(node.children[i + 1])
                    node.keys[i] = succ
                    self._delete(node.children[i + 1], succ['k'])
                else:
                    self._merge(node, i)
                    self._delete(node.children[i], key)
        else:
            if node.leaf:
                return
            if len(node.children[i].keys) < t:
                self._fill(node, i)
                i = 0
                while i < len(node.keys) and key > node.keys[i]['k']:
                    i += 1
            if i < len(node.children):
                self._delete(node.children[i], key)

    def _get_pred(self, node):
        while not node.leaf:
            node = node.children[-1]
        return node.keys[-1]

    def _get_succ(self, node):
        while not node.leaf:
            node = node.children[0]
        return node.keys[0]

    def _merge(self, parent, i):
        child = parent.children[i]
        sibling = parent.children[i + 1]
        child.keys.append(parent.keys.pop(i))
        child.keys.extend(sibling.keys)
        if not child.leaf:
            child.children.extend(sibling.children)
        parent.children.pop(i + 1)

    def _fill(self, parent, i):
        t = self.t
        if i > 0 and len(parent.children[i - 1].keys) >= t:
            self._borrow_prev(parent, i)
        elif i < len(parent.children) - 1 and len(parent.children[i + 1].keys) >= t:
            self._borrow_next(parent, i)
        else:
            if i < len(parent.children) - 1:
                self._merge(parent, i)
            else:
                self._merge(parent, i - 1)

    def _borrow_prev(self, parent, i):
        child = parent.children[i]
        sibling = parent.children[i - 1]
        child.keys.insert(0, parent.keys[i - 1])
        parent.keys[i - 1] = sibling.keys.pop()
        if not sibling.leaf:
            child.children.insert(0, sibling.children.pop())

    def _borrow_next(self, parent, i):
        child = parent.children[i]
        sibling = parent.children[i + 1]
        child.keys.append(parent.keys[i])
        parent.keys[i] = sibling.keys.pop(0)
        if not sibling.leaf:
            child.children.append(sibling.children.pop(0))

    def inorder(self, node=None):
        if node is None:
            node = self.root
        result = []
        for i, kv in enumerate(node.keys):
            if not node.leaf and i < len(node.children):
                result.extend(self.inorder(node.children[i]))
            result.append(kv['k'])
        if not node.leaf and len(node.children) > len(node.keys):
            result.extend(self.inorder(node.children[-1]))
        return result

    def count_nodes(self, node=None):
        if node is None:
            node = self.root
        if not node.keys:
            return 0
        count = 1
        for child in node.children:
            count += self.count_nodes(child)
        return count

    def get_height(self, node=None):
        if node is None:
            node = self.root
        if node.leaf:
            return 1
        return 1 + self.get_height(node.children[0])

    def to_dict(self):
        return self.root.to_dict()



# DATABASE STATE

students = {} # { id: { id, last, first, gender, year, cls } }
id_tree  = BTree()
nam_tree = BTree()

def _insert(sv):
    students[sv['id']] = sv
    id_tree.insert(sv['id'], sv['id'])
    nam_tree.insert((sv['last'] + ' ' + sv['first']).lower(), sv['id'])

def _delete(sid):
    sv = students.get(sid)
    if not sv:
        return False
    nam_tree.delete((sv['last'] + ' ' + sv['first']).lower())
    id_tree.delete(sid)
    del students[sid]
    return True

# Seed data
for sv in [
    {'id':'SV001','last':'Nguyen Van','first':'An',   'gender':'Nam','year':2002,'cls':'CNTT01'},
    {'id':'SV002','last':'Tran Thi',  'first':'Bich', 'gender':'Nu', 'year':2003,'cls':'CNTT02'},
    {'id':'SV003','last':'Le Van',    'first':'Cuong', 'gender':'Nam','year':2001,'cls':'CNTT01'},
    {'id':'SV004','last':'Pham Thi',  'first':'Dung',  'gender':'Nu', 'year':2002,'cls':'CNTT03'},
    {'id':'SV005','last':'Hoang Van', 'first':'Em',    'gender':'Nam','year':2003,'cls':'CNTT02'},
]:
    _insert(sv)


# REST API ROUTES

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

# GET all students
@app.route('/api/students', methods=['GET'])
def get_students():
    rows = sorted(students.values(), key=lambda s: s['id'])
    return jsonify({
        'data': rows,
        'total': len(rows),
        'index_id':   {'nodes': id_tree.count_nodes(),  'height': id_tree.get_height(),  'inorder': id_tree.inorder(),  'tree': id_tree.to_dict()},
        'index_name': {'nodes': nam_tree.count_nodes(), 'height': nam_tree.get_height(), 'inorder': nam_tree.inorder(), 'tree': nam_tree.to_dict()},
    })

# POST insert
@app.route('/api/students', methods=['POST'])
def add_student():
    body = request.get_json()
    sid   = (body.get('id') or '').strip()
    last  = (body.get('last') or '').strip()
    first = (body.get('first') or '').strip()
    gen   = (body.get('gender') or 'Nam').strip()
    yr    = body.get('year')
    cls   = (body.get('cls') or '').strip()

    if not all([sid, last, first, yr, cls]):
        return jsonify({'ok': False, 'message': "Error: All fields are required."}), 400
    if sid in students:
        return jsonify({'ok': False, 'message': f"Error: Duplicate key value '{sid}' violates PRIMARY KEY constraint 'PK_SinhVien'."}), 409

    sv = {'id': sid, 'last': last, 'first': first, 'gender': gen, 'year': int(yr), 'cls': cls}
    t0 = time.time()
    _insert(sv)
    ms = round((time.time() - t0) * 1000, 2)

    return jsonify({
        'ok': True,
        'message': f"(1 row affected)",
        'timing': f"Execution time: {ms}ms",
        'inserted': sv,
        'index_id':   {'nodes': id_tree.count_nodes(),  'height': id_tree.get_height(),  'inorder': id_tree.inorder(),  'tree': id_tree.to_dict()},
        'index_name': {'nodes': nam_tree.count_nodes(), 'height': nam_tree.get_height(), 'inorder': nam_tree.inorder(), 'tree': nam_tree.to_dict()},
    })

# DELETE by id
@app.route('/api/students/<sid>', methods=['DELETE'])
def delete_student(sid):
    if sid not in students:
        return jsonify({'ok': False, 'message': f"Error: No row found with MaSV = '{sid}'."}), 404
    t0 = time.time()
    _delete(sid)
    ms = round((time.time() - t0) * 1000, 2)

    return jsonify({
        'ok': True,
        'message': "(1 row affected)",
        'timing': f"Execution time: {ms}ms",
        'index_id':   {'nodes': id_tree.count_nodes(),  'height': id_tree.get_height(),  'inorder': id_tree.inorder(),  'tree': id_tree.to_dict()},
        'index_name': {'nodes': nam_tree.count_nodes(), 'height': nam_tree.get_height(), 'inorder': nam_tree.inorder(), 'tree': nam_tree.to_dict()},
    })

# GET search
@app.route('/api/students/search', methods=['GET'])
def search_student():
    by   = request.args.get('by', 'id')
    q    = (request.args.get('q') or '').strip()
    t0   = time.time()

    found = None
    if by == 'id':
        r = id_tree.search(q)
        if r:
            found = students.get(q)
    else:
        r = nam_tree.search(q.lower())
        if r:
            sid = r['node'].keys[r['index']]['v']
            found = students.get(sid)

    ms = round((time.time() - t0) * 1000, 2)
    if found:
        return jsonify({'ok': True, 'data': found, 'message': "(1 row affected)", 'timing': f"Execution time: {ms}ms"})
    return jsonify({'ok': False, 'data': None, 'message': "(0 rows affected)", 'timing': f"Execution time: {ms}ms"})

# GET index tree structure
@app.route('/api/index/<which>', methods=['GET'])
def get_index(which):
    tree = id_tree if which == 'id' else nam_tree
    return jsonify({
        'tree':    tree.to_dict(),
        'inorder': tree.inorder(),
        'nodes':   tree.count_nodes(),
        'height':  tree.get_height(),
    })


if __name__ == '__main__':
    app.run(debug=True, port=5000)
