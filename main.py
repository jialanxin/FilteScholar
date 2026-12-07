import re
from typing import List, Dict, Set
import argparse

def import_text_by_paragraphs(file_path: str) -> List[str]:
    """
    读取文本文件并根据双换行符将其拆分为段落。

    :param file_path: 文本文件的路径。
    :return: 段落列表。
    """
    with open(file_path, 'r', encoding='utf-8') as file:
        text = file.read()

    paragraphs = text.split('\n\n')  # 根据双换行符拆分
    return paragraphs

def create_regex_pattern(journals: Set[str]) -> re.Pattern:
    """
    创建用于匹配目标期刊的正则表达式模式。

    :param journals: 期刊名称集合。
    :return: 编译后的正则表达式模式。
    """
    pattern = r'\b(' + '|'.join(re.escape(journal) for journal in journals) + r')\b'
    return re.compile(pattern, re.IGNORECASE)

def normalize_article_key(paragraph: str) -> str:
    """
    基于标题和期刊行生成稳定的文章去重键。

    :param paragraph: 输入段落。
    :return: 用于去重的规范化键。
    """
    lines = [line.strip() for line in paragraph.strip().split('\n') if line.strip()]
    if not lines:
        return ''

    lines[0] = re.sub(r'^\[\w+\]\s*', '', lines[0]).strip()
    title = re.sub(r'\s+', ' ', lines[0]).casefold()
    journal_line = re.sub(r'\s+', ' ', lines[1]).casefold() if len(lines) > 1 else ''
    return f"{title}\n{journal_line}"

def filter_paragraphs_containing_keywords(paragraphs: List[str]) -> Dict[str, Set[str]]:
    """
    过滤包含目标期刊关键词的段落。

    :param paragraphs: 段落列表。
    :return: 将关键词映射到段落集合的字典。
    """
    target_journals = {
        'Nature', 'Science', 'Science Advances', 'Advanced Materials',
        'Advanced Functional Materials', 'arxiv', 'Physical Review X',
        'Physical Review Letters', 'Nano Letters', 'ACS Nano'
    }
    target_pattern = create_regex_pattern(target_journals)

    partial_pattern = r'\b(Advanced Functional(?: Materials)?)\b'
    partial_regex = re.compile(partial_pattern, re.IGNORECASE)

    exclude_pattern = r'\b(Small Science|Journal of.*Science|.*Science & Technology|Science China|Materials Science|IOP Science|Advanced Science|Applied Surface Science|APS Open Science|Light: Science(?:\s*&\s*[^,]*)?|Chemical Science|Structural Science|Advanced Materials Technologies|Progress in Natural Science|Science and Technology(?: of)?|Semiconductor Science and(?:\s+Technology)?|Solid-State Science(?:\s*&\s*Research)?|Surface Science|Cell Reports Physical Science|Mechanics of Advanced Materials and Structures|AVS Quantum Science|Quantum Science|Superconductor Science|IEEE Transactions on Network Science and(?: Engineering)?|.*Science and Materials|SN Computer Science)\b'
    exclude_regex = re.compile(exclude_pattern, re.IGNORECASE)

    keyword_paragraphs: Dict[str, Set[str]] = {}
    keyword_mapping = {
        'science advances': 'Science',
        'nature': 'Nature',
        'advanced materials': 'Advanced Materials', 
        'advanced functional materials': 'Advanced Materials',
        'acs nano': 'ACS Nano',
        'nano letters': 'Nano Letters',
        'physical review x': 'Physical Review X',
        'physical review letters': 'Physical Review Letters',
        'arxiv': 'arXiv'
    }

    for paragraph in paragraphs:
        # 标准化处理：去除首尾空白和多余换行符
        paragraph = paragraph.strip()
        lines = paragraph.strip().split('\n')
        
        # 移除首行的[PDF][HTML]等前缀
        if lines:
            lines[0] = re.sub(r'^\[\w+\]\s*', '', lines[0]).strip()
            
        if len(lines) < 2:
            continue  # 跳过不完整的条目

        journal_line = lines[1].strip()
        match = re.search(target_pattern, journal_line)
        partial_match = re.search(partial_regex, journal_line)

        if match or partial_match:
            keyword = match.group(0).strip() if match else 'Advanced Functional Materials'
            if re.search(exclude_regex, journal_line):
                continue  # 排除特定期刊

            keyword = keyword_mapping.get(keyword.lower(), keyword)

            if keyword.lower() == 'nature':
                nature_pattern = r'\b(Nature|Nature [A-Z][a-z]+)\b'
                nature_match = re.search(nature_pattern, journal_line)
                if nature_match:
                    keyword = nature_match.group(0)

            if keyword not in keyword_paragraphs:
                keyword_paragraphs[keyword] = set()
            normalized_paragraph = '\n'.join(lines)
            article_key = normalize_article_key(normalized_paragraph)

            if not any(normalize_article_key(existing) == article_key for existing in keyword_paragraphs[keyword]):
                keyword_paragraphs[keyword].add(normalized_paragraph)

    return keyword_paragraphs

def calculate_diff_paragraphs(new_paragraphs: Dict[str, Set[str]], 
                             old_paragraphs: Dict[str, Set[str]]) -> Dict[str, Set[str]]:
    """
    计算新旧段落之间的差异内容
    
    :param new_paragraphs: 新文件中的段落字典（关键词 -> 段落集合）
    :param old_paragraphs: 所有旧文件的合并段落字典
    :return: 包含差异内容的段落字典
    """
    diff_paragraphs = {}
    
    for keyword, new_para_set in new_paragraphs.items():
        # 如果关键词在所有旧文件中都不存在，添加所有新段落
        if keyword not in old_paragraphs:
            diff_paragraphs[keyword] = new_para_set
        else:
            # 仅添加旧文件中不存在的新段落
            old_keys = {normalize_article_key(paragraph) for paragraph in old_paragraphs[keyword]}
            diff_set = {
                paragraph for paragraph in new_para_set
                if normalize_article_key(paragraph) not in old_keys
            }
            if diff_set:
                diff_paragraphs[keyword] = diff_set
                
    return diff_paragraphs

def format_paragraph(paragraph: str) -> str:
    """
    格式化段落以用于Markdown输出。

    :param paragraph: 输入段落。
    :return: 格式化后的段落。
    """
    paragraph = paragraph.strip()
    lines = paragraph.split('\n')
    if len(lines) > 1:
        return f"**{lines[0]}**\n*{lines[1]}*\n{''.join(lines[2:])}\n\n"
    else:
        return f"**{lines[0]}**\n\n"

def save_to_markdown(paragraphs: Dict[str, Set[str]], file_name: str = "FileScholar.md") -> None:
    """
    将过滤后的段落保存到Markdown文件中，按指定顺序排序期刊标签。

    :param paragraphs: 将关键词映射到段落集合的字典。
    :param file_name: 输出Markdown文件的名称。
    """
    # 定义排序顺序
    sorted_order = [
        'Science', 
        'Nature', 
        'Physical Review X',
        'Physical Review Letters',
        'Advanced Materials',
        'Nano Letters',
        'ACS Nano',
        'arXiv'
    ]
    
    # 分离出需要排序的期刊和其他期刊
    ordered_keys = [k for k in sorted_order if k in paragraphs]
    other_keys = sorted([k for k in paragraphs.keys() if k not in sorted_order])
    
    with open(file_name, 'w', encoding='utf-8') as file:
        # 先写排序的期刊
        for keyword in ordered_keys:
            file.write(f"# {keyword}\n\n")
            for paragraph in sorted(paragraphs[keyword]):  # 段落按字母排序
                formatted_paragraph = format_paragraph(paragraph)
                file.write(formatted_paragraph)
        
        # 最后写其他期刊（按字母顺序）
        if other_keys:
            for keyword in other_keys:
                file.write(f"# {keyword}\n\n")  # 一级标题
                for paragraph in sorted(paragraphs[keyword]):
                    formatted_paragraph = format_paragraph(paragraph)
                    file.write(formatted_paragraph)

if __name__ == "__main__":
    # 文件路径设置
    new_file = "merged_eml_content_20261207_103854.txt"  # 本次新文件
    old_files = [  # 手动控制参与比较的旧文件范围
        "merged_eml_content_20260106_142240.txt",
        "merged_eml_content_20260123_104350.txt",
        "merged_eml_content_20260203_103826.txt",
        "merged_eml_content_20260227_203804.txt",
        "merged_eml_content_20260303_145505.txt",
        "merged_eml_content_20260308_161604.txt",
        "merged_eml_content_20260319_163753.txt",
        "merged_eml_content_20260402_173111.txt",
        "merged_eml_content_20260508_154530.txt",
        "merged_eml_content_20260602_164137.txt",
        "merged_eml_content_20260619_160707.txt",
        "merged_eml_content_20260706_190337.txt",
        "merged_eml_content_20260718_172442.txt",
        "merged_eml_content_20260718_174927.txt",
        "merged_eml_content_20260729_120705.txt",
        "merged_eml_content_20260807_175939.txt",
        "merged_eml_content_20260813_173825.txt",
        "merged_eml_content_20260821_164853.txt",
        "merged_eml_content_20260825_205102.txt",
        "merged_eml_content_20260902_165641.txt",
        "merged_eml_content_20260907_204922.txt",
        "merged_eml_content_20260919_090414.txt",
        "merged_eml_content_20260926_185042.txt",
        "merged_eml_content_20260929_190159.txt",
        "merged_eml_content_20261005_184123.txt",
        "merged_eml_content_20261010_105151.txt",
        "merged_eml_content_20261016_143537.txt",
        "merged_eml_content_20261021_102359.txt",
        "merged_eml_content_20261105_084859.txt",
        "merged_eml_content_20261117_185517.txt"
        # 可以添加或删除旧文件来手动控制比较范围
    ]
    output_file = "FileScholar.md"  # 输出文件名

    print(f"本次处理文件: {new_file}")

    # 处理新文件
    new_paragraphs = import_text_by_paragraphs(new_file)
    new_keyword_paragraphs = filter_paragraphs_containing_keywords(new_paragraphs)

    # 创建一个字典来存储所有旧文件中的段落
    all_old_paragraphs = {}
    
    # 处理所有旧文件
    for old_file in old_files:
        try:
            old_paragraphs = import_text_by_paragraphs(old_file)
            old_keyword_paragraphs = filter_paragraphs_containing_keywords(old_paragraphs)
            
            # 合并所有旧文件的内容
            for keyword, para_set in old_keyword_paragraphs.items():
                if keyword not in all_old_paragraphs:
                    all_old_paragraphs[keyword] = para_set
                else:
                    all_old_paragraphs[keyword].update(para_set)
            print(f"成功读取并处理文件: {old_file}")
        except FileNotFoundError:
            print(f"警告: 找不到旧文件 {old_file}，将跳过此文件")
            continue
        except Exception as e:
            print(f"警告: 处理文件 {old_file} 时发生错误: {str(e)}，将跳过此文件")
            continue

    # 计算差异内容
    diff_paragraphs = calculate_diff_paragraphs(new_keyword_paragraphs, all_old_paragraphs)

    # 保存差异到markdown文件
    save_to_markdown(diff_paragraphs, output_file)
    print(f"差异内容已保存到: {output_file}")
    print(f"处理完成。比较的旧文件数量: {len(old_files)}")
