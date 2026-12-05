const QUESTIONS = [
  {
    question: 'Kenapa penyedia bisa “tidak tersedia”?',
    answer:
      'Kredensial atau layanan opsional belum diset, misalnya Tavily, SearXNG, atau Obscura. Itu kondisi normal: proses lain tetap berjalan dan klasifikasi memakai aturan deterministik.',
  },
  {
    question: 'Kenapa ekspor masih pendek?',
    answer:
      'Hanya kandidat yang disetujui operator yang masuk daftar submit. Halaman Ekspor menampilkan jumlah yang siap dan yang belum.',
  },
  {
    question: 'Di mana akses konsol dan Swagger?',
    answer:
      'Konsol operator dibuka melalui tombol Buka Konsol Operator, sedangkan Swagger backend tersedia di /docs pada alamat backend.',
  },
]

export function LandingFaq() {
  return (
    <>
      <div className="lp-faq-intro" id="faq">
        <span className="lp-pill lp-pill--light">FAQ</span>
        <h2>Pertanyaan yang Sering Diajukan</h2>
        <p>Temukan jawaban untuk pertanyaan umum seputar Judolint.</p>
        <a className="lp-button lp-button--outline" href="#faq-list">
          Lihat Semua FAQ <span aria-hidden="true">→</span>
        </a>
      </div>
      <div className="lp-faq-list" id="faq-list">
        {QUESTIONS.map((item) => (
          <details key={item.question}>
            <summary>{item.question}</summary>
            <p>{item.answer}</p>
          </details>
        ))}
      </div>
    </>
  )
}
