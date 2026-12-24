import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import com.sun.management.OperatingSystemMXBean;
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import org.apache.lucene.analysis.core.WhitespaceAnalyzer;
import org.apache.lucene.analysis.standard.StandardTokenizer;
import org.apache.lucene.document.BinaryDocValuesField;
import org.apache.lucene.document.Document;
import org.apache.lucene.document.Field;
import org.apache.lucene.document.FieldType;
import org.apache.lucene.document.StoredField;
import org.apache.lucene.index.DirectoryReader;
import org.apache.lucene.index.FieldInfo;
import org.apache.lucene.index.IndexOptions;
import org.apache.lucene.index.IndexWriter;
import org.apache.lucene.index.IndexWriterConfig;
import org.apache.lucene.index.IndexableField;
import org.apache.lucene.index.LeafReader;
import org.apache.lucene.index.LogByteSizeMergePolicy;
import org.apache.lucene.index.PostingsEnum;
import org.apache.lucene.index.SegmentReader;
import org.apache.lucene.index.SerialMergeScheduler;
import org.apache.lucene.index.StoredFields;
import org.apache.lucene.index.Term;
import org.apache.lucene.index.Terms;
import org.apache.lucene.index.TermsEnum;
import org.apache.lucene.search.BooleanClause;
import org.apache.lucene.search.BooleanQuery;
import org.apache.lucene.search.DocIdSetIterator;
import org.apache.lucene.search.IndexSearcher;
import org.apache.lucene.search.Query;
import org.apache.lucene.search.ScoreDoc;
import org.apache.lucene.search.TermQuery;
import org.apache.lucene.search.TopDocs;
import org.apache.lucene.search.TopScoreDocCollectorManager;
import org.apache.lucene.search.TotalHits;
import org.apache.lucene.search.similarities.BM25Similarity;
import org.apache.lucene.store.Directory;
import org.apache.lucene.store.FSDirectory;
import org.apache.lucene.util.ArrayUtil;
import org.apache.lucene.util.BytesRef;
import org.apache.lucene.util.Version;

/**
 * Phần chạy thẳng trong JVM của lucene_baseline.py, không qua cầu nối Python-Java.
 *
 * <p>Dòng đầu của stdin là yêu cầu dạng JSON, kết quả ghi ra stdout. Đường dẫn đi qua JSON (UTF-8)
 * vì trên Windows, Java làm hỏng tham số dòng lệnh có chữ ngoài bảng mã ANSI.
 */
public final class LuceneBench {
    private static final String CONTENTS = "contents";
    private static final String ID = "id";
    private static final ObjectMapper JSON = new ObjectMapper();

    /**
     * Mặc định của {@code IndexSearcher.search(query, k)}: đếm đúng tới 1000 tài liệu khớp, sau đó được bỏ
     * qua những khối tài liệu chắc chắn không vào top-k.
     */
    private static final int TOTAL_HITS_THRESHOLD = 1000;

    private LuceneBench() {}

    public static void main(String[] args) throws IOException {
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        JsonNode job = JSON.readTree(in.readLine());
        String command = job.get("command").asText();
        try (Directory directory = FSDirectory.open(Path.of(job.get("index").asText()))) {
            if (command.equals("index")) {
                index(directory, in);
                return;
            }
            try (DirectoryReader reader = DirectoryReader.open(directory)) {
                if (reader.leaves().size() != 1 || reader.hasDeletions()) {
                    throw new IllegalStateException("chỉ mục phải là một đoạn, không có tài liệu đã xóa");
                }
                LeafReader leaf = reader.leaves().get(0).reader();
                switch (command) {
                    case "stats" -> JSON.writeValue(System.out, stats(reader, leaf));
                    case "terms" -> writeTerms(leaf);
                    case "compare" -> compare(leaf, in);
                    case "search" -> JSON.writeValue(System.out, search(reader, job));
                    default -> throw new IllegalArgumentException("lệnh lạ: " + command);
                }
            }
        }
    }

    /**
     * Lập chỉ mục các dòng "mã, TAB, âm tiết cách nhau một dấu cách" thành một đoạn duy nhất. Dòng trống báo
     * đã hết tài liệu; chưa thấy nó thì chưa ghi nhận gì, và chỉ mục cũ trong thư mục (nếu có) còn nguyên.
     *
     * <p>Các trường giống DefaultLuceneDocumentGenerator của Anserini (-pretokenized -storePositions),
     * nên SimpleSearcher của Pyserini đọc được, trừ hai điểm:
     *
     * <ul>
     *   <li>Anserini tách từ bằng WhitespaceAnalyzer mặc định, vốn cắt từ dài hơn 255 ký tự thành nhiều
     *       khúc; kho Wikipedia có hai từ như vậy. Ở đây nới giới hạn để từ của Lucene trùng tuyệt đối
     *       với từ của ta. Từ dài quá mức IndexWriter chấp nhận (32766 byte) gây lỗi chứ không bị cắt.
     *   <li>Không lập chỉ mục ngược cho mã tài liệu, nên các tệp từ điển chỉ chứa từ của kho.
     * </ul>
     */
    private static void index(Directory directory, BufferedReader in) throws IOException {
        FieldType type = new FieldType();
        type.setIndexOptions(IndexOptions.DOCS_AND_FREQS_AND_POSITIONS);
        type.freeze();
        IndexWriterConfig config =
                new IndexWriterConfig(new WhitespaceAnalyzer(StandardTokenizer.MAX_TOKEN_LENGTH_LIMIT));
        config.setOpenMode(IndexWriterConfig.OpenMode.CREATE);
        config.setCommitOnClose(false); // mặc định thì lỗi giữa chừng để lại một chỉ mục thiếu tài liệu
        config.setUseCompoundFile(false); // để đo được từng loại tệp
        config.setRAMBufferSizeMB(256);
        // Chỉ gộp các đoạn kề nhau và gộp ngay trong luồng này: tài liệu giữ nguyên thứ tự docID.
        config.setMergePolicy(new LogByteSizeMergePolicy());
        config.setMergeScheduler(new SerialMergeScheduler());
        try (IndexWriter writer = new IndexWriter(directory, config)) {
            for (String line = nextLine(in); !line.isEmpty(); line = nextLine(in)) {
                int tab = line.indexOf('\t');
                String id = line.substring(0, tab);
                Document document = new Document();
                document.add(new StoredField(ID, id));
                document.add(new BinaryDocValuesField(ID, new BytesRef(id))); // Anserini phá hòa bằng nó
                document.add(new Field(CONTENTS, line.substring(tab + 1), type));
                writer.addDocument(document);
            }
            writer.forceMerge(1);
            writer.commit();
        }
    }

    private static String nextLine(BufferedReader in) throws IOException {
        String line = in.readLine();
        if (line == null) {
            throw new EOFException("dữ liệu vào bị ngắt giữa chừng");
        }
        return line;
    }

    /**
     * Nhận đúng các dòng như khi lập chỉ mục và so với văn bản dựng lại từ danh sách tài liệu và vị trí của
     * mọi từ. Khớp hết nghĩa là chỉ mục chứa đúng mọi âm tiết ở đúng vị trí, không thừa không thiếu.
     */
    private static void compare(LeafReader leaf, BufferedReader in) throws IOException {
        List<String> words = new ArrayList<>();
        words.add(""); // số hiệu 0: vị trí không có từ nào
        int[][] documents = new int[leaf.maxDoc()][0];
        int[] lengths = new int[leaf.maxDoc()];
        TermsEnum terms = leaf.terms(CONTENTS).iterator();
        PostingsEnum postings = null;
        for (BytesRef term = terms.next(); term != null; term = terms.next()) {
            postings = terms.postings(postings, PostingsEnum.POSITIONS);
            int doc;
            while ((doc = postings.nextDoc()) != DocIdSetIterator.NO_MORE_DOCS) {
                for (int i = postings.freq(); i > 0; i--) {
                    int position = postings.nextPosition();
                    documents[doc] = ArrayUtil.grow(documents[doc], position + 1);
                    documents[doc][position] = words.size();
                    lengths[doc] = Math.max(lengths[doc], position + 1);
                }
            }
            words.add(term.utf8ToString());
        }

        StoredFields stored = leaf.storedFields();
        for (int doc = 0; doc < leaf.maxDoc(); doc++) {
            String id = stored.document(doc).get(ID);
            StringBuilder line = new StringBuilder(id).append('\t');
            for (int i = 0; i < lengths[doc]; i++) {
                line.append(i == 0 ? "" : " ").append(words.get(documents[doc][i]));
            }
            if (!nextLine(in).contentEquals(line)) {
                throw new IllegalStateException("chỉ mục đã cũ: khác với kho từ tài liệu " + id);
            }
        }
        if (!nextLine(in).isEmpty()) {
            throw new IllegalStateException("chỉ mục đã cũ: kho có thêm tài liệu");
        }
    }

    /** Thống kê của chỉ mục và những gì được lưu cho từng trường. */
    private static ObjectNode stats(DirectoryReader reader, LeafReader leaf) throws IOException {
        ObjectNode out = JSON.createObjectNode();
        out.put("lucene", Version.LATEST.toString());
        out.put("codec", ((SegmentReader) leaf).getSegmentInfo().info.getCodec().getName());
        out.put("n_docs", leaf.numDocs());
        Terms terms = leaf.terms(CONTENTS);
        out.put("n_terms", terms.size());
        out.put("n_postings", terms.getSumDocFreq());
        out.put("n_tokens", terms.getSumTotalTermFreq());
        out.put("avgdl", (double) terms.getSumTotalTermFreq() / terms.getDocCount());

        ObjectNode fields = out.putObject("fields");
        for (FieldInfo info : leaf.getFieldInfos()) {
            ObjectNode field = fields.putObject(info.name);
            field.put("index_options", info.getIndexOptions().toString());
            field.put("norms", info.hasNorms());
            field.put("term_vectors", info.hasTermVectors());
            field.put("doc_values", info.getDocValuesType().toString());
        }

        // Duyệt mọi tài liệu: chỉ được lưu mã số, và thứ tự nội bộ phải trùng thứ tự mã số.
        StoredFields stored = leaf.storedFields();
        Set<String> names = new TreeSet<>();
        boolean ascending = true;
        long previous = Long.MIN_VALUE;
        for (int doc = 0; doc < leaf.maxDoc(); doc++) {
            Document document = stored.document(doc);
            for (IndexableField field : document) {
                names.add(field.name());
            }
            long id = Long.parseLong(document.get(ID));
            ascending &= id > previous;
            previous = id;
        }
        ArrayNode storedFields = out.putArray("stored_fields");
        names.forEach(storedFields::add);
        out.put("ids_ascending", ascending);

        // Chỉ những tệp mà lần ghi nhận cuối dùng tới; tệp khác nằm cùng thư mục không thuộc chỉ mục.
        ObjectNode files = out.putObject("files");
        for (String name : reader.getIndexCommit().getFileNames()) {
            files.put(name, reader.directory().fileLength(name));
        }
        return out;
    }

    /** Mỗi dòng: từ, docFreq, totalTermFreq. */
    private static void writeTerms(LeafReader leaf) throws IOException {
        try (BufferedWriter out =
                new BufferedWriter(new OutputStreamWriter(System.out, StandardCharsets.UTF_8))) {
            TermsEnum terms = leaf.terms(CONTENTS).iterator();
            for (BytesRef term = terms.next(); term != null; term = terms.next()) {
                out.write(term.utf8ToString() + "\t" + terms.docFreq() + "\t" + terms.totalTermFreq() + "\n");
            }
        }
    }

    /** Chạy cả bộ truy vấn {@code repeat} lượt sau khi làm nóng; chỉ bấm giờ IndexSearcher.search. */
    private static ObjectNode search(DirectoryReader reader, JsonNode job) throws IOException {
        IndexSearcher searcher = new IndexSearcher(reader); // không có Executor nên chỉ dùng một luồng
        searcher.setQueryCache(null); // cho chắc: Lucene chỉ dùng bộ đệm này với truy vấn không tính điểm
        searcher.setSimilarity(new BM25Similarity(job.get("k1").floatValue(), job.get("b").floatValue()));
        int k = job.get("k").asInt();
        int repeat = job.get("repeat").asInt();

        Query[] queries = new Query[job.get("queries").size()];
        for (int q = 0; q < queries.length; q++) {
            BooleanQuery.Builder builder = new BooleanQuery.Builder();
            for (JsonNode term : job.get("queries").get(q)) {
                builder.add(new TermQuery(new Term(CONTENTS, term.asText())), BooleanClause.Occur.SHOULD);
            }
            queries[q] = builder.build();
        }

        // Lần gọi đầu chỉ đặt mốc; lần gọi sau khi đo trả về tải trung bình của cả máy kể từ mốc đó.
        var machine = (OperatingSystemMXBean) ManagementFactory.getOperatingSystemMXBean();
        machine.getCpuLoad();

        // Ít nhất một lượt đầy đủ, rồi lặp tới khi đủ thời gian để bộ biên dịch JIT ổn định.
        long warmup = (long) (job.get("warmup_seconds").asDouble() * 1e9);
        long begin = System.nanoTime();
        int passes = 0;
        do {
            for (Query query : queries) {
                topK(searcher, query, k);
            }
            passes++;
        } while (System.nanoTime() - begin < warmup);

        long[][] nanos = new long[queries.length][repeat];
        TopDocs[] results = new TopDocs[queries.length];
        for (int r = 0; r < repeat; r++) {
            for (int q = 0; q < queries.length; q++) {
                long start = System.nanoTime();
                TopDocs top = topK(searcher, queries[q], k);
                nanos[q][r] = System.nanoTime() - start;
                results[q] = top;
            }
        }

        ObjectNode out = JSON.createObjectNode();
        out.put("cpu_load", machine.getCpuLoad());
        out.put("ram_bytes", machine.getTotalMemorySize());
        out.put("java", Runtime.version().toString());
        out.put("jvm", System.getProperty("java.vm.vendor") + ", " + System.getProperty("java.vm.name"));
        out.put("similarity", searcher.getSimilarity().toString());
        out.put("total_hits_threshold", TOTAL_HITS_THRESHOLD);
        out.put("warmup_passes", passes);
        ArrayNode rows = out.putArray("queries");
        StoredFields stored = searcher.storedFields();
        for (int q = 0; q < queries.length; q++) {
            ObjectNode row = rows.addObject();
            ArrayNode times = row.putArray("nanos");
            for (long value : nanos[q]) {
                times.add(value);
            }
            ArrayNode docs = row.putArray("docs");
            ArrayNode scores = row.putArray("scores");
            for (ScoreDoc hit : results[q].scoreDocs) {
                docs.add(Long.parseLong(stored.document(hit.doc).get(ID)));
                scores.add(hit.score);
            }
            row.put("total_hits", results[q].totalHits.value());
            row.put("total_hits_exact", results[q].totalHits.relation() == TotalHits.Relation.EQUAL_TO);
        }
        return out;
    }

    /** Đúng việc mà {@code searcher.search(query, k)} làm, nhưng ngưỡng đếm được ghi rõ. */
    private static TopDocs topK(IndexSearcher searcher, Query query, int k) throws IOException {
        return searcher.search(query, new TopScoreDocCollectorManager(k, TOTAL_HITS_THRESHOLD));
    }
}
