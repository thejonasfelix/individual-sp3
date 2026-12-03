DROP DATABASE IF EXISTS lowLatency;

CREATE DATABASE lowLatency;  

-- drop database lowLatency;

USE lowLatency;

CREATE TABLE empresa( 
id_empresa INT PRIMARY KEY AUTO_INCREMENT,
razao_social VARCHAR(100) NOT NULL,
nome_fantasia VARCHAR(100) NOT NULL,
apelido VARCHAR(60) NOT NULL,
cnpj CHAR(14) NOT NULL UNIQUE
);

CREATE TABLE cargo(
id_cargo INT PRIMARY KEY AUTO_INCREMENT,
descricao VARCHAR(45) NOT NULL
);

CREATE TABLE usuario(
id_usuario INT PRIMARY KEY AUTO_INCREMENT, 
nome VARCHAR(60) NOT NULL,
cpf CHAR(11) NOT NULL UNIQUE,
email VARCHAR(80),
senha VARCHAR(255) NOT NULL,
fk_empresa INT NOT NULL,
fk_cargo INT NOT NULL, 
ativo BOOLEAN NOT NULL DEFAULT TRUE,

CONSTRAINT fk_usuario_empresa 
	FOREIGN KEY (fk_empresa) 	
		REFERENCES empresa(id_empresa),

CONSTRAINT fk_usuario_cargo 
	FOREIGN KEY (fk_cargo) 	
		REFERENCES cargo(id_cargo)
);

CREATE TABLE tipo_contato(
id_tipo_contato INT PRIMARY KEY AUTO_INCREMENT,
descricao VARCHAR(30) NOT NULL
);

CREATE TABLE contato(
id_contato INT  PRIMARY KEY AUTO_INCREMENT,
descricao VARCHAR(45),
fk_empresa INT, 
fk_usuario INT, 
fk_tipo_contato INT NOT NULL, 

CONSTRAINT fk_contato_empresa
	FOREIGN KEY(fk_empresa)
		REFERENCES empresa(id_empresa),

CONSTRAINT fk_contato_usuario
	FOREIGN KEY(fk_usuario)
		REFERENCES usuario(id_usuario),
        
CONSTRAINT fk_contato_tipo
	FOREIGN KEY (fk_tipo_contato)
        REFERENCES tipo_contato(id_tipo_contato),
        
CONSTRAINT chk_contato_dono
    CHECK ((fk_empresa IS NOT NULL AND fk_usuario IS NULL) OR
		   (fk_empresa IS NULL AND fk_usuario IS NOT NULL))
);

CREATE TABLE endereco(
id_endereco INT PRIMARY KEY AUTO_INCREMENT,
cep CHAR(8) NOT NULL,
endereco VARCHAR(100) NOT NULL,
numero INT NOT NULL,
complemento VARCHAR(20),
cidade VARCHAR(30) NOT NULL,
UF CHAR(2) NOT NULL,
fk_empresa INT NOT NULL,

CONSTRAINT fk_endereco_empresa
	FOREIGN KEY (fk_empresa)
		REFERENCES empresa(id_empresa)
);
CREATE TABLE slack (
id INT PRIMARY KEY AUTO_INCREMENT,
titulo VARCHAR(45) NOT NULL,
conteudo VARCHAR(45) NOT NULL,
canal VARCHAR(45) NOT NULL,
fk_empresa INT NOT NULL,

CONSTRAINT fk_empresa
FOREIGN KEY (fk_empresa)
REFERENCES empresa(id_empresa)

);


CREATE TABLE status_servidor(
id_status INT PRIMARY KEY AUTO_INCREMENT, 
descricao VARCHAR(45)
);

CREATE TABLE sistema_operacional(
id_sistema_operacional INT PRIMARY KEY AUTO_INCREMENT,
nome VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE servidor(
id_servidor INT AUTO_INCREMENT PRIMARY KEY,
hostname VARCHAR(50),
mac_adress VARCHAR(45),
fk_sistema_operacional INT NOT NULL,
fk_empresa INT NOT NULL,
fk_status INT NOT NULL, 

CONSTRAINT fk_servidor_sistema_operacional
	FOREIGN KEY (fk_sistema_operacional)
        REFERENCES sistema_operacional(id_sistema_operacional),

CONSTRAINT fk_servidor_status
	FOREIGN KEY (fk_status) 
		REFERENCES status_servidor(id_status),
        
CONSTRAINT fk_servidor_empresa
	FOREIGN KEY(fk_empresa)
		REFERENCES empresa(id_empresa)
);

CREATE TABLE componente(
id_componente INT AUTO_INCREMENT PRIMARY KEY,
nome VARCHAR(50) NOT NULL
);

CREATE TABLE servidor_componente(
fk_servidor INT NOT NULL, 
fk_componente INT NOT NULL,

FOREIGN KEY (fk_servidor) 
	REFERENCES servidor(id_servidor), 
        
FOREIGN KEY (fk_componente)
	REFERENCES componente(id_componente),

PRIMARY KEY(fk_servidor, fk_componente)
);

CREATE TABLE metrica(
id_metrica INT PRIMARY KEY AUTO_INCREMENT, 
descricao VARCHAR(45) NOT NULL
);

CREATE TABLE componente_metrica(
fk_componente INT NOT NULL, 
fk_metrica INT NOT NULL, 

FOREIGN KEY (fk_componente)
	REFERENCES componente(id_componente),

FOREIGN KEY (fk_metrica)
	REFERENCES metrica(id_metrica),
    
PRIMARY KEY(fk_componente, fk_metrica)
);

CREATE TABLE alerta (
    id_alerta INT PRIMARY KEY AUTO_INCREMENT,
    descricao VARCHAR(45) NOT NULL,
    cor VARCHAR(20) NOT NULL
);

CREATE TABLE limite(
id_limite INT AUTO_INCREMENT PRIMARY KEY,
fk_servidor INT NOT NULL,
fk_componente INT NOT NULL,
fk_metrica INT NOT NULL,
fk_alerta INT NOT NULL,
valor DECIMAL(10,2) NOT NULL,

CONSTRAINT fk_limite_servidor_componente
    FOREIGN KEY (fk_servidor, fk_componente)
      REFERENCES servidor_componente(fk_servidor, fk_componente),

CONSTRAINT fk_limite_componente_metrica
    FOREIGN KEY (fk_componente, fk_metrica)
      REFERENCES componente_metrica(fk_componente, fk_metrica),

 CONSTRAINT fk_limite_alerta
    FOREIGN KEY (fk_alerta)
		REFERENCES alerta(id_alerta)
);

CREATE TABLE unidade_medida(
id_unidade INT PRIMARY KEY AUTO_INCREMENT , 
descricao VARCHAR(45)
);

CREATE TABLE leitura(
id_leitura INT AUTO_INCREMENT PRIMARY KEY,
fk_servidor INT NOT NULL,
fk_componente INT NOT NULL,
fk_metrica INT NOT NULL,
valor DECIMAL(10,2) NOT NULL,
fk_unidade_medida INT NOT NULL, 
dia_hora DATETIME DEFAULT CURRENT_TIMESTAMP,
fk_alerta INT NOT NULL, 

CONSTRAINT fk_leitura_alerta
    FOREIGN KEY (fk_alerta)
		REFERENCES alerta(id_alerta),

CONSTRAINT fk_leitura_servidor_componente
    FOREIGN KEY (fk_servidor, fk_componente)
        REFERENCES servidor_componente(fk_servidor, fk_componente),

CONSTRAINT fk_leitura_componente_metrica
    FOREIGN KEY (fk_componente, fk_metrica)
        REFERENCES componente_metrica(fk_componente, fk_metrica),

CONSTRAINT fk_leitura_unidade_medida
    FOREIGN KEY (fk_unidade_medida)
        REFERENCES unidade_medida(id_unidade)
);

CREATE TABLE empresa_componente(
    fk_empresa INT NOT NULL,
    fk_componente INT NOT NULL,

    PRIMARY KEY (fk_empresa, fk_componente),

    CONSTRAINT fk_empresa_componente_empresa
        FOREIGN KEY (fk_empresa)
        REFERENCES empresa(id_empresa),

    CONSTRAINT fk_empresa_componente_componente
        FOREIGN KEY (fk_componente)
        REFERENCES componente(id_componente)
);

CREATE TABLE ranking_processos(
	id_ranking INT PRIMARY KEY AUTO_INCREMENT,
    fk_servidor INT,
    posicao INT,
    pid INT,
    usuario VARCHAR(100),
    nome_processo VARCHAR(100) DEFAULT 'desconhecido',
    cpu_porcent DOUBLE(5, 2),
    ram_porcent DOUBLE(5, 2),
    dia_hora DATETIME,
    CONSTRAINT fk_servidor_ranking_processos FOREIGN KEY (fk_servidor) REFERENCES servidor(id_servidor),
    CONSTRAINT uk_servidor_posicao UNIQUE (fk_servidor, posicao));


CREATE TABLE servidor_componente_metrica (
    fk_servidor INT NOT NULL,
    fk_componente INT NOT NULL,
    fk_metrica INT NOT NULL,
    ativo BOOLEAN NOT NULL DEFAULT TRUE,

    PRIMARY KEY (fk_servidor, fk_componente, fk_metrica),

    CONSTRAINT fk_scm_servidor_componente
        FOREIGN KEY (fk_servidor, fk_componente)
        REFERENCES servidor_componente(fk_servidor, fk_componente),

    CONSTRAINT fk_scm_componente_metrica
        FOREIGN KEY (fk_componente, fk_metrica)
        REFERENCES componente_metrica(fk_componente, fk_metrica)
);

CREATE TABLE historico_disponibilidade (
    id_evento INT PRIMARY KEY AUTO_INCREMENT,
    fk_servidor INT NOT NULL,
    inicio_queda DATETIME NOT NULL,
    fim_queda DATETIME NULL,
    duracao_segundos INT NULL,

    CONSTRAINT fk_historico_servidor
        FOREIGN KEY (fk_servidor)
        REFERENCES servidor(id_servidor)
);
-- Dash jonas
CREATE TABLE IF NOT EXISTS leitura_gateway (
    id_leitura INT PRIMARY KEY AUTO_INCREMENT,
    fk_servidor INT NOT NULL DEFAULT 3,
    soft_irq_pct DECIMAL(5,2) NOT NULL,          
    latencia_fila_ms DECIMAL(6,3) NOT NULL,      
    slippage_estimado_rs DECIMAL(7,4) NOT NULL,
    throughput_msgs INT NOT NULL DEFAULT 0,
    ordens_rejeitadas INT NOT NULL DEFAULT 0,
    p95_latencia_ms DECIMAL(6,3) NULL,
    p99_latencia_ms DECIMAL(6,3) NULL,
    fk_alerta INT NOT NULL DEFAULT 1,           
    dia_hora DATETIME DEFAULT CURRENT_TIMESTAMP,
    
    CONSTRAINT fk_leitura_gw_servidor 
        FOREIGN KEY (fk_servidor) REFERENCES servidor(id_servidor),
    CONSTRAINT fk_leitura_gw_alerta
        FOREIGN KEY (fk_alerta) REFERENCES alerta(id_alerta)
);

INSERT INTO empresa (razao_social, nome_fantasia, apelido, cnpj) 
VALUES ('B3 S.A. - Brasil, Bolsa, Balcao', 'B3', 'Bolsa BR', '09346601000125');

INSERT INTO cargo (descricao) VALUES ('Gestor');
INSERT INTO cargo (descricao) VALUES ('Analista de Infraestrutura');

INSERT INTO tipo_contato (descricao) VALUES ('Celular');
INSERT INTO tipo_contato (descricao) VALUES ('Telefone Fixo');

INSERT INTO usuario (nome, cpf, email, senha, fk_empresa, fk_cargo) 
VALUES ('João', '11122233344', 'gestor@b3.com.br', '12345', 1, 1);

INSERT INTO contato (fk_empresa, fk_usuario, fk_tipo_contato) 
VALUES (NULL, 1, 1);

insert into sistema_operacional values (default, 'linux'),
(default, 'windows'),
(default, 'mac_os');

insert into status_servidor values
	(default, 'ativo'),
    (default, 'inativo'),
    (default, 'manutenção');
    
    
 
insert into servidor values 
(default, 'matching-engine-01', '02F1031522A9', 1, 1, 1),
(default, 'market-data-01', '18C10D153B9F', 1, 1, 1);

insert into metrica values 
(default, 'Uso (%)'),
(default, 'Interrupções de software (%)'),
(default, 'IOWait'),
(default, 'Uso da SWAP (%)'),
(default, 'IOPS (MB/s)'),
(default, 'Pacotes Enviados (KB)'),
(default, 'Pacotes Recebidos (KB)'),
(default, 'Pacotes Perdidos'),
(default, 'Pacotes com Erro'),
(default, 'Top5 Processos'),
(default, 'Processos zumbis');

insert into componente values
(default, 'cpu'),
(default, 'ram'),
(default, 'disco'),
(default, 'rede'),
(default, 'processos');

insert into alerta values 
(default, 'normal', 'verde'),
(default, 'alerta', 'laranja'),
(default, 'critico', 'vermelho');

insert into unidade_medida values 
(default, '%'),
(default, 'Double'),
(default, 'MB/s'),
(default, 'KB'),
(default, 'INT');

INSERT INTO servidor_componente (fk_servidor, fk_componente) VALUES 
(1, 4), 
(2, 4),
(1, 1),
(1, 2),
(1, 3),
(2, 1),
(2, 2),
(2, 3),
(1, 5);

INSERT INTO componente_metrica (fk_componente, fk_metrica) VALUES 
(4, 6), 
(4, 7),
(4, 8),
(4, 9),
(1, 1),
(1, 2),
(1, 3),
(2, 1),
(2, 4),
(3, 1),
(3, 5),
(5, 10),
(5, 11);

INSERT INTO limite (fk_servidor, fk_componente, fk_metrica, fk_alerta, valor) VALUES 
(1, 1, 1, 2, 70),
(1, 1, 1, 3, 90),
(1, 1, 2, 2, 10),
(1, 1, 2, 3, 20),
(1, 1, 3, 2, 10),
(1, 1, 3, 3, 25),
(1, 2, 1, 2, 75),
(1, 2, 1, 3, 90),
(1, 2, 4, 2, 30),
(1, 2, 4, 3, 60),
(1, 3, 1, 2, 80),
(1, 3, 1, 3, 95),
(1, 3, 5, 2, 1000),
(1, 3, 5, 3, 3000),
(1, 4, 6, 2, 2000),
(1, 4, 6, 3, 4000),
(1, 4, 7, 2, 3000),
(1, 4, 7, 3, 5000),
(1, 4, 8, 2, 30),
(1, 4, 8, 3, 50),
(1, 4, 9, 2, 60),
(1, 4, 9, 3, 80),
(1, 5, 11, 2, 10),
(1, 5, 11, 3, 50);

-- Dash jonas
INSERT INTO servidor (id_servidor, hostname, mac_adress, fk_sistema_operacional, fk_empresa, fk_status) 
VALUES (3, 'GW-ROTEAMENTO-FIX-03', '00:1B:44:11:3A:B7', 1, 1, 1)
ON DUPLICATE KEY UPDATE hostname = VALUES(hostname);

-- --- Dash jonas
INSERT IGNORE INTO servidor_componente (fk_servidor, fk_componente) VALUES 
(3, 1),
(3, 4);

-- Dash jonas
INSERT IGNORE INTO metrica (id_metrica, descricao) VALUES 
(2, 'Interrupcoes SW (SoftIRQ)'),
(12, 'Latencia Fila FIX'),
(13, 'Slippage Estimado'),
(14, 'Throughput Mensagens'),
(15, 'Ordens Rejeitadas');

INSERT IGNORE INTO componente_metrica (fk_componente, fk_metrica) VALUES 
(1, 2),
(4, 12),  
(4, 13),  
(4, 14),  
(4, 15);  

-- Registra os limites de alerta/crítico para o Servidor 3 - dash jonas
INSERT IGNORE INTO limite (fk_servidor, fk_componente, fk_metrica, fk_alerta, valor) VALUES
(3, 1, 2, 2, 30.0),   
(3, 1, 2, 3, 60.0),   
(3, 4, 12, 2, 0.50),
(3, 4, 12, 3, 1.20),  
(3, 4, 13, 2, 0.01),  
(3, 4, 13, 3, 0.04),
(3, 4, 14, 2, 10000.0),
(3, 4, 14, 3, 20000.0),
(3, 4, 15, 2, 0.0),
(3, 4, 15, 3, 1.0);


CREATE USER IF NOT EXISTS 'client_java'@'%' IDENTIFIED BY 'Sptech#2026';
GRANT SELECT ON lowLatency.* TO 'client_java'@'%';
GRANT INSERT ON lowLatency.leitura TO 'client_java'@'%';
GRANT INSERT ON lowLatency.slack TO 'client_java'@'%';

CREATE USER IF NOT EXISTS 'script_python'@'%' IDENTIFIED BY 'Sptech#2026';
GRANT SELECT ON lowLatency.* TO 'script_python'@'%';
GRANT INSERT ON lowLatency.leitura TO 'script_python'@'%';
GRANT INSERT ON lowLatency.slack TO 'script_python'@'%';
GRANT INSERT, UPDATE, DELETE ON lowLatency.ranking_processos TO 'script_python'@'%';

CREATE USER IF NOT EXISTS 'client_java_k'@'%' IDENTIFIED BY 'Sptech#2026';
GRANT SELECT ON lowLatency.* TO 'client_java_k'@'%';
GRANT INSERT ON lowLatency.leitura TO 'client_java_k'@'%';
GRANT INSERT ON lowLatency.slack TO 'client_java_k'@'%';

CREATE USER IF NOT EXISTS 'script_python_k'@'%' IDENTIFIED BY 'Sptech#2026';
GRANT SELECT ON lowLatency.* TO 'script_python_k'@'%';
GRANT INSERT ON lowLatency.leitura TO 'script_python_k'@'%';
GRANT INSERT ON lowLatency.slack TO 'script_python_k'@'%';
GRANT INSERT, UPDATE, DELETE ON lowLatency.ranking_processos TO 'script_python_k'@'%';

CREATE USER IF NOT EXISTS 'client_java_j'@'%' IDENTIFIED BY 'Sptech#2026';
GRANT SELECT ON lowLatency.* TO 'client_java_j'@'%';
GRANT INSERT ON lowLatency.leitura TO 'client_java_j'@'%';
GRANT ALL PRIVILEGES ON lowLatency.leitura_gateway TO 'client_java_j'@'%';
GRANT INSERT ON lowLatency.slack TO 'client_java_j'@'%';

-- --- Dash jonas
CREATE USER IF NOT EXISTS 'script_python_j'@'%' IDENTIFIED BY 'Sptech#2026';
GRANT SELECT ON lowLatency.* TO 'script_python_j'@'%';
GRANT INSERT ON lowLatency.leitura TO 'script_python_j'@'%';
GRANT ALL PRIVILEGES ON lowLatency.leitura_gateway TO 'script_python_j'@'%';
GRANT INSERT ON lowLatency.slack TO 'script_python_j'@'%';

FLUSH PRIVILEGES; 

CREATE VIEW view_apresentacao AS
SELECT 
    l.id_leitura,
    s.hostname AS Servidor,
    c.nome AS Componente,
    m.descricao AS Metrica,
    l.valor AS Valor,
    u.descricao AS "Unidade Medida",
    l.dia_hora AS "Dia e Hora",
    a.descricao AS Alerta,
    a.cor AS "Cor do Alerta"
FROM leitura l
JOIN servidor s 
    ON l.fk_servidor = s.id_servidor
JOIN componente c 
    ON l.fk_componente = c.id_componente
JOIN metrica m 
    ON l.fk_metrica = m.id_metrica
JOIN unidade_medida u 
    ON l.fk_unidade_medida = u.id_unidade
JOIN alerta a 
    ON l.fk_alerta = a.id_alerta;

-- select para vizualizar edição de servidor 
    
SELECT
    s.id_servidor,
    s.hostname,
    s.mac_adress,
    so.nome AS sistema_operacional,
    e.nome_fantasia AS empresa,
    ss.descricao AS status
FROM servidor AS s
INNER JOIN sistema_operacional AS so
    ON s.fk_sistema_operacional = so.id_sistema_operacional
INNER JOIN empresa AS e
    ON s.fk_empresa = e.id_empresa
INNER JOIN status_servidor AS ss
    ON s.fk_status = ss.id_status
ORDER BY s.id_servidor;
    
    
-- select para vizualizar edição de componente 
SELECT
    s.hostname AS Servidor,
    c.nome AS Componente,
    m.descricao AS Metrica,
    a.descricao AS Classificacao,
    l.valor AS Valor_Limite
FROM limite l
INNER JOIN servidor s
    ON s.id_servidor = l.fk_servidor
INNER JOIN componente c
    ON c.id_componente = l.fk_componente
INNER JOIN metrica m
    ON m.id_metrica = l.fk_metrica
INNER JOIN alerta a
    ON a.id_alerta = l.fk_alerta
WHERE
    l.fk_servidor = 1
    AND l.fk_componente = 1
    AND l.fk_metrica = 1;
    
    
-- select para vizualizar edição de usuário 
SELECT
    u.id_usuario,
    u.nome,
    u.cpf,
    u.email,
    c.descricao AS cargo,
    e.nome_fantasia AS empresa
FROM usuario u
INNER JOIN cargo c
    ON u.fk_cargo = c.id_cargo
INNER JOIN empresa e
    ON u.fk_empresa = e.id_empresa
WHERE u.id_usuario = 1;

-- select para vizualizar soft delete de servidor 
SELECT
    s.id_servidor,
    s.hostname,
    st.descricao AS status
FROM servidor s
INNER JOIN status_servidor st
    ON s.fk_status = st.id_status;
    
-- select para listar apenas os usuário ativos (soft delete)
SELECT
    u.id_usuario,
    u.nome,
    u.cpf,
    u.email,
    c.descricao AS cargo,
    e.nome_fantasia AS empresa
FROM usuario u
INNER JOIN cargo c
    ON u.fk_cargo = c.id_cargo
INNER JOIN empresa e
    ON u.fk_empresa = e.id_empresa
WHERE u.ativo = TRUE;

INSERT IGNORE INTO servidor_componente_metrica
    (fk_servidor, fk_componente, fk_metrica)
SELECT
    sc.fk_servidor,
    sc.fk_componente,
    cm.fk_metrica
FROM servidor_componente sc
INNER JOIN componente_metrica cm
    ON cm.fk_componente = sc.fk_componente;
    
    SELECT *
FROM servidor_componente_metrica
ORDER BY fk_servidor, fk_componente, fk_metrica;

-- select para vizualizar o soft delete de componente
SELECT
    scm.fk_servidor,
    s.hostname,
    scm.fk_componente,
    c.nome AS componente,
    scm.fk_metrica,
    m.descricao AS metrica,
    scm.ativo
FROM servidor_componente_metrica scm
INNER JOIN servidor s
    ON s.id_servidor = scm.fk_servidor
INNER JOIN componente c
    ON c.id_componente = scm.fk_componente
INNER JOIN metrica m
    ON m.id_metrica = scm.fk_metrica
ORDER BY s.hostname, c.nome, m.descricao;

-- select para vizualizar o delete de servidor
SELECT * FROM servidor;

-- Deixa as buscas por servidor/componente/métrica/tempo rápidas
CREATE INDEX idx_leitura_busca
    ON leitura (fk_servidor, fk_componente, fk_metrica, dia_hora);
    
-- o "normal" de cada servidor + componente + métrica
    CREATE OR REPLACE VIEW vw_baseline AS
SELECT
    fk_servidor,
    fk_componente,
    fk_metrica,
    AVG(valor)         AS media,
    STDDEV_SAMP(valor) AS desvio,
    COUNT(*)           AS qtd_leituras
FROM leitura
WHERE dia_hora >= NOW() - INTERVAL 7 DAY
  AND dia_hora <  NOW() - INTERVAL 10 MINUTE
  AND (fk_componente, fk_metrica) IN ((1,1), (2,1), (2,4), (3,5))
GROUP BY fk_servidor, fk_componente, fk_metrica;

-- Situação atual
CREATE OR REPLACE VIEW vw_situacao_atual AS
WITH ultima AS (
    SELECT l.*,
           ROW_NUMBER() OVER (
               PARTITION BY fk_servidor, fk_componente, fk_metrica
               ORDER BY dia_hora DESC, id_leitura DESC
           ) AS rn
    FROM leitura l
    WHERE (fk_componente, fk_metrica) IN ((1,1), (2,1), (2,4), (3,5))
      AND dia_hora >= NOW() - INTERVAL 1 HOUR
)

SELECT
    s.id_servidor,
    s.hostname,
    c.nome             AS componente,
    m.descricao        AS metrica,
    u.fk_componente,
    u.fk_metrica,
    u.valor            AS valor_atual,
    ROUND(b.media, 2)  AS media,
    ROUND(b.desvio, 2) AS desvio,
    ROUND((u.valor - b.media) / NULLIF(b.desvio, 0), 2) AS z_score,
    u.dia_hora
FROM ultima u
JOIN vw_baseline b
  ON b.fk_servidor   = u.fk_servidor
 AND b.fk_componente = u.fk_componente
 AND b.fk_metrica    = u.fk_metrica
JOIN servidor   s ON s.id_servidor   = u.fk_servidor
JOIN componente c ON c.id_componente = u.fk_componente
JOIN metrica    m ON m.id_metrica    = u.fk_metrica
WHERE u.rn = 1;

SELECT * FROM vw_baseline;
SELECT * FROM vw_situacao_atual;
 
SET SESSION cte_max_recursion_depth = 10000;

INSERT INTO leitura
    (fk_servidor, fk_componente, fk_metrica, valor, fk_unidade_medida, dia_hora, fk_alerta)
WITH RECURSIVE tempo (n) AS (
    SELECT 0
    UNION ALL
    SELECT n + 1 FROM tempo WHERE n < 3599
),
metricas (fk_componente, fk_metrica, padrao, variacao, fk_unidade) AS (
    SELECT 1, 1, 30, 8, 1 UNION ALL   -- CPU
    SELECT 2, 1, 60, 4, 1 UNION ALL   -- RAM
    SELECT 2, 4,  5, 1, 1 UNION ALL   -- Swap
    SELECT 3, 5, 10, 5, 3             -- IOPS
),
base AS (
    SELECT s.id_servidor, m.fk_componente, m.fk_metrica, m.variacao, m.fk_unidade,
        COALESCE((
            SELECT AVG(l.valor) FROM leitura l
            WHERE l.fk_servidor = s.id_servidor
              AND l.fk_componente = m.fk_componente
              AND l.fk_metrica = m.fk_metrica
              AND l.dia_hora >= NOW() - INTERVAL 1 HOUR
        ), m.padrao) AS media
		FROM servidor s
			INNER JOIN servidor_componente sc
				ON sc.fk_servidor = s.id_servidor
			INNER JOIN metricas m
				ON m.fk_componente = sc.fk_componente
			INNER JOIN componente_metrica cm
				ON cm.fk_componente = m.fk_componente
					AND cm.fk_metrica = m.fk_metrica
		WHERE s.fk_status = 1
)
SELECT b.id_servidor, b.fk_componente, b.fk_metrica,
    ROUND(LEAST(IF(b.fk_unidade = 1, 100, 999999),
          GREATEST(0, b.media + (RAND() - 0.5) * 2 * b.variacao)), 2),
    b.fk_unidade,
    NOW() - INTERVAL 15 MINUTE - INTERVAL (t.n * 6) SECOND,
    1
FROM base b
CROSS JOIN tempo t;



-- select para vizualizar a disponibilidade dos servidores 
SELECT *
FROM historico_disponibilidade
WHERE fk_servidor = 1
ORDER BY id_evento DESC;

-- Views para a demonstracao do projeto lowLatency.
-- Execute no banco existente. Nao recria o banco nem altera os dados.
USE lowLatency;

-- CRUD 1: usuario (inclusive inativos, para comprovar o soft delete).
CREATE OR REPLACE VIEW vw_crud_usuario AS
SELECT
    u.id_usuario,
    u.nome,
    u.cpf,
    u.email,
    c.descricao AS cargo,
    e.nome_fantasia AS empresa,
    CASE WHEN u.ativo = TRUE THEN 'Ativo' ELSE 'Inativo' END AS status
FROM usuario u
JOIN cargo c ON c.id_cargo = u.fk_cargo
JOIN empresa e ON e.id_empresa = u.fk_empresa;

-- CRUD 2: servidor.
CREATE OR REPLACE VIEW vw_crud_servidor AS
SELECT
    s.id_servidor,
    s.hostname,
    s.mac_adress AS mac_address,
    so.nome AS sistema_operacional,
    e.nome_fantasia AS empresa,
    st.descricao AS status
FROM servidor s
JOIN sistema_operacional so ON so.id_sistema_operacional = s.fk_sistema_operacional
JOIN empresa e ON e.id_empresa = s.fk_empresa
JOIN status_servidor st ON st.id_status = s.fk_status;

-- CRUD 3: configuracao de componente/metrica por servidor.
-- Cada linha corresponde a um limite. O LEFT JOIN evidencia cadastros
-- sem a associacao necessaria para a exclusao logica.
CREATE OR REPLACE VIEW vw_crud_componente AS
SELECT
    l.id_limite,
    s.hostname AS servidor,
    c.nome AS componente,
    m.descricao AS metrica,
    a.descricao AS classificacao,
    l.valor AS valor_limite,
    CASE
        WHEN scm.ativo IS NULL THEN 'Sem associacao'
        WHEN scm.ativo = TRUE THEN 'Ativo'
        ELSE 'Inativo'
    END AS status
FROM limite l
JOIN servidor s ON s.id_servidor = l.fk_servidor
JOIN componente c ON c.id_componente = l.fk_componente
JOIN metrica m ON m.id_metrica = l.fk_metrica
JOIN alerta a ON a.id_alerta = l.fk_alerta
LEFT JOIN servidor_componente_metrica scm
    ON scm.fk_servidor = l.fk_servidor
    AND scm.fk_componente = l.fk_componente
    AND scm.fk_metrica = l.fk_metrica;

-- Persistencia Java: rede (componente 4 no script enviado).
CREATE OR REPLACE VIEW vw_capturas_java AS
SELECT
    l.id_leitura,
    s.hostname AS servidor,
    c.nome AS componente,
    m.descricao AS metrica,
    l.valor,
    u.descricao AS unidade_medida,
    a.descricao AS alerta,
    l.dia_hora
FROM leitura l
JOIN servidor s ON s.id_servidor = l.fk_servidor
JOIN componente c ON c.id_componente = l.fk_componente
JOIN metrica m ON m.id_metrica = l.fk_metrica
JOIN unidade_medida u ON u.id_unidade = l.fk_unidade_medida
JOIN alerta a ON a.id_alerta = l.fk_alerta
WHERE l.fk_componente = 4;

-- Persistencia Python: CPU (1), RAM (2), disco (3) e processos (5).
-- O ranking de processos esta em outra tabela; aqui aparecem apenas leituras.
CREATE OR REPLACE VIEW vw_capturas_python AS
SELECT
    l.id_leitura,
    s.hostname AS servidor,
    c.nome AS componente,
    m.descricao AS metrica,
    l.valor,
    u.descricao AS unidade_medida,
    a.descricao AS alerta,
    l.dia_hora
FROM leitura l
JOIN servidor s ON s.id_servidor = l.fk_servidor
JOIN componente c ON c.id_componente = l.fk_componente
JOIN metrica m ON m.id_metrica = l.fk_metrica
JOIN unidade_medida u ON u.id_unidade = l.fk_unidade_medida
JOIN alerta a ON a.id_alerta = l.fk_alerta
WHERE l.fk_componente IN (1, 2, 3, 5);

-- CONSULTAS PARA O VIDEO (execute separadamente apos cada acao na web).
SELECT * FROM vw_crud_usuario ORDER BY id_usuario DESC LIMIT 10;
SELECT * FROM vw_crud_servidor ORDER BY id_servidor DESC LIMIT 10;

-- Troque o hostname pelo servidor de teste, se necessario.
SELECT * FROM vw_crud_componente
WHERE servidor = 'matching-engine-01'
ORDER BY id_limite DESC LIMIT 10;

-- Execute cada SELECT duas vezes, com o agente em execucao.
-- Ajuste o hostname conforme o servidor monitorado na EC2.
SELECT * FROM vw_capturas_java
WHERE servidor = 'matching-engine-01'
ORDER BY id_leitura DESC LIMIT 8;

SELECT * FROM vw_capturas_python
WHERE servidor = 'matching-engine-01'
ORDER BY id_leitura DESC LIMIT 16;

SELECT
    TABLE_NAME,
    CONSTRAINT_NAME,
    REFERENCED_TABLE_NAME
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = 'lowLatency'
AND REFERENCED_TABLE_NAME = 'servidor';
